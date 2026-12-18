from datetime import timedelta
from http import HTTPStatus
from unittest.mock import patch

import pytest
from django.core.cache import cache
from django.db.models import F
from django.utils import timezone

from ams.entities.tests.factories import EntityFactory
from ams.resources.cache import resource_home_cache_key
from ams.resources.models import Resource
from ams.resources.models import ResourceComponentView
from ams.resources.models import ResourceView
from ams.resources.tests.factories import ResourceCategoryFactory
from ams.resources.tests.factories import ResourceComponentFactory
from ams.resources.tests.factories import ResourceFactory
from ams.resources.tests.factories import ResourceTagFactory
from ams.users.tests.factories import UserFactory

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("locmem_cache"),
]


class TestResourceHomeView:
    def test_get(self, client):
        response = client.get("/en/resources/")
        assert response.status_code == HTTPStatus.OK

    def test_shows_only_published(self, client):
        published = ResourceFactory(published=True)
        unpublished = ResourceFactory(published=False)
        response = client.get("/en/resources/")
        resources = list(response.context["resources"])
        assert published in resources
        assert unpublished not in resources

    def test_resource_count_in_context(self, client):
        ResourceFactory.create_batch(3, published=True)
        ResourceFactory(published=False)
        response = client.get("/en/resources/")
        expected_component_count = 3
        assert response.context["resource_count"] == expected_component_count

    def test_component_count_in_context(self, client):
        resource = ResourceFactory(published=True)
        ResourceComponentFactory(
            resource=resource,
            component_url="https://a.example.com/",
        )
        ResourceComponentFactory(
            resource=resource,
            component_url="https://b.example.com/",
        )
        # Component on unpublished resource should not be counted
        unpublished = ResourceFactory(published=False)
        ResourceComponentFactory(
            resource=unpublished,
            component_url="https://c.example.com/",
        )
        response = client.get("/en/resources/")
        expected_component_count = 2
        assert response.context["component_count"] == expected_component_count

    def test_caps_at_latest_limit(self, client):
        ResourceFactory.create_batch(15, published=True)
        response = client.get("/en/resources/")
        expected_resource_count = 5
        assert len(response.context["resources"]) == expected_resource_count

    def test_ordered_by_datetime_added_descending(self, client):
        older = ResourceFactory(published=True)
        newer = ResourceFactory(published=True)
        response = client.get("/en/resources/")
        resources = list(response.context["resources"])
        assert resources.index(newer) < resources.index(older)

    def test_shows_latest_resources_heading(self, client):
        ResourceFactory(published=True)
        response = client.get("/en/resources/")
        assert "Latest resources" in response.content.decode()


class TestResourceDetailView:
    def test_get_with_slug(self, client):
        resource = ResourceFactory(published=True)
        response = client.get(resource.get_absolute_url())
        assert response.status_code == HTTPStatus.OK

    def test_redirect_without_slug(self, client):
        resource = ResourceFactory(published=True)
        response = client.get(f"/en/resources/resource/{resource.pk}/")
        assert response.status_code == HTTPStatus.MOVED_PERMANENTLY
        assert resource.get_absolute_url() in response.url

    def test_redirect_without_slug_records_no_view(self, client):
        resource = ResourceFactory(published=True)
        client.get(f"/en/resources/resource/{resource.pk}/")
        assert ResourceView.objects.count() == 0

    def test_records_exactly_one_view(self, client):
        resource = ResourceFactory(published=True)
        client.get(resource.get_absolute_url())
        assert ResourceView.objects.filter(resource=resource).count() == 1
        resource.refresh_from_db()
        assert resource.view_count == 1

    def test_visiting_twice_records_two_views(self, client):
        resource = ResourceFactory(published=True)
        client.get(resource.get_absolute_url())
        client.get(resource.get_absolute_url())
        expected_view_count = 2
        assert (
            ResourceView.objects.filter(resource=resource).count()
            == expected_view_count
        )
        resource.refresh_from_db()
        assert resource.view_count == expected_view_count

    def test_view_does_not_bump_datetime_updated(self, client):
        resource = ResourceFactory(published=True)
        original_datetime_updated = resource.datetime_updated
        client.get(resource.get_absolute_url())
        resource.refresh_from_db()
        assert resource.datetime_updated == original_datetime_updated

    def test_unpublished_returns_404(self, client):
        resource = ResourceFactory(published=False)
        response = client.get(resource.get_absolute_url(), follow=True)
        assert response.status_code == HTTPStatus.NOT_FOUND

    def test_components_of_in_context(self, client):
        parent = ResourceFactory(published=True)
        child = ResourceFactory(published=True)
        ResourceComponentFactory(resource=parent, component_resource=child)
        response = client.get(child.get_absolute_url())
        components_of = list(response.context["components_of"])
        assert len(components_of) == 1
        assert components_of[0].resource == parent

    def test_components_of_excludes_unpublished_parent(self, client):
        unpublished_parent = ResourceFactory(published=False)
        child = ResourceFactory(published=True)
        ResourceComponentFactory(resource=unpublished_parent, component_resource=child)
        response = client.get(child.get_absolute_url())
        assert list(response.context["components_of"]) == []


class TestResourceThumbnail:
    def test_card_renders_thumbnail_when_set(self, client):
        ResourceFactory(published=True, with_thumbnail=True)
        response = client.get("/en/resources/")
        assert b"resource-card__thumbnail" in response.content

    def test_card_has_no_thumbnail_markup_when_unset(self, client):
        ResourceFactory(published=True)
        response = client.get("/en/resources/")
        assert b"resource-card__thumbnail" not in response.content

    def test_detail_renders_thumbnail_when_set(self, client):
        resource = ResourceFactory(published=True, with_thumbnail=True)
        response = client.get(resource.get_absolute_url())
        assert resource.thumbnail_detail.url.encode() in response.content

    def test_detail_description_is_sanitised(self, client):
        """Test resource HTML keeps formatting but drops script."""
        resource = ResourceFactory(
            published=True,
            description=(
                "<p><strong>Kept</strong></p><script>alert(1)</script>"
                "<img src=x onerror=alert(2)>"
            ),
        )

        response = client.get(resource.get_absolute_url())

        content = response.content.decode()
        assert "<p><strong>Kept</strong></p>" in content
        assert "alert(" not in content

    def test_thumbnail_url_is_not_signed(self, client):
        resource = ResourceFactory(published=True, with_thumbnail=True)
        assert "X-Amz-" not in resource.thumbnail.url


class TestResourceTagAutomaticColouring:
    def test_card_renders_derived_colour_for_tag_without_own_colour(self, client):
        category = ResourceCategoryFactory(
            gradient_start_colour="#3a86ff",
            gradient_end_colour="#ff006e",
        )
        tag = ResourceTagFactory(category=category, color="")
        resource = ResourceFactory(published=True)
        resource.tags.add(tag)
        response = client.get("/en/resources/")
        assert tag.style_attrs.encode() in response.content

    def test_card_falls_back_to_plain_badge_without_gradient_start_colour(
        self,
        client,
    ):
        category = ResourceCategoryFactory(gradient_start_colour="")
        tag = ResourceTagFactory(category=category, color="")
        resource = ResourceFactory(published=True)
        resource.tags.add(tag)
        response = client.get("/en/resources/")
        assert b"text-bg-light border" in response.content


class TestResourceComponentAccessView:
    def test_nonexistent_component_returns_404(self, client):
        response = client.get("/en/resources/component/99999/download/")
        assert response.status_code == HTTPStatus.NOT_FOUND

    def test_unpublished_resource_returns_404(self, client):
        resource = ResourceFactory(published=False)
        component = ResourceComponentFactory(
            resource=resource,
            component_url="https://example.com/",
        )
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.NOT_FOUND
        assert ResourceComponentView.objects.count() == 0

    def test_url_component_redirects_and_records_one_view(self, client):
        resource = ResourceFactory(published=True)
        component = ResourceComponentFactory(
            resource=resource,
            component_url="https://example.com/",
        )
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND
        assert response.url == "https://example.com/"
        assert ResourceComponentView.objects.filter(component=component).count() == 1
        component.refresh_from_db()
        assert component.view_count == 1

    def test_post_returns_405(self, client):
        response = client.post("/en/resources/component/1/download/")
        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED

    def test_recursive_component_redirects_to_child_resource_and_records_view(
        self,
        client,
    ):
        parent = ResourceFactory(published=True)
        child = ResourceFactory(published=True)
        component = ResourceComponentFactory(
            resource=parent,
            component_url="",
            component_resource=child,
        )
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND
        assert response.url == child.get_absolute_url()
        assert ResourceComponentView.objects.filter(component=component).count() == 1

    def test_file_component_redirects_to_file_url(self, client, file_storage):
        resource = ResourceFactory(published=True)
        component = ResourceComponentFactory(resource=resource, with_file=True)
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND
        assert "test.pdf" in response.url
        assert ResourceComponentView.objects.filter(component=component).count() == 1

    def test_component_access_url_name_works(self, client, file_storage):
        resource = ResourceFactory(published=True)
        component = ResourceComponentFactory(resource=resource, with_file=True)
        response = client.get(f"/en/resources/component/{component.pk}/access/")
        assert response.status_code == HTTPStatus.FOUND

    def test_permission_denied_records_no_view(self, client, file_storage):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        component = ResourceComponentFactory(resource=resource, with_file=True)
        with patch(
            "ams.resources.views.user_has_active_membership",
            return_value=False,
        ):
            response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FORBIDDEN
        assert ResourceComponentView.objects.count() == 0


class TestResourceSearchView:
    def test_get_without_query_returns_200(self, client):
        response = client.get("/en/resources/search/")
        assert response.status_code == HTTPStatus.OK

    def test_get_without_query_returns_empty_results(self, client):
        ResourceFactory(published=True)
        response = client.get("/en/resources/search/")
        assert list(response.context["results"]) == []

    def test_q_in_context(self, client):
        response = client.get("/en/resources/search/?q=python")
        assert response.context["q"] == "python"

    def test_finds_resource_by_name(self, client):
        resource = ResourceFactory(name="Python tutorial", published=True)
        response = client.get("/en/resources/search/?q=python")
        assert resource in list(response.context["results"])

    def test_finds_resource_by_description(self, client):
        resource = ResourceFactory(
            name="Unrelated title",
            description="This covers Django web framework concepts.",
            published=True,
        )
        response = client.get("/en/resources/search/?q=django")
        assert resource in list(response.context["results"])

    def test_excludes_unpublished_resources(self, client):
        ResourceFactory(name="Hidden resource", published=False)
        response = client.get("/en/resources/search/?q=hidden")
        assert list(response.context["results"]) == []

    def test_name_match_ranks_higher_than_description_match(self, client):
        name_match = ResourceFactory(
            name="Python guide",
            description="A general resource.",
            published=True,
        )
        desc_match = ResourceFactory(
            name="General guide",
            description="Covers Python programming.",
            published=True,
        )
        response = client.get("/en/resources/search/?q=python")
        results = list(response.context["results"])
        assert results.index(name_match) < results.index(desc_match)

    def test_websearch_quoted_phrase(self, client):
        resource = ResourceFactory(
            name="Machine learning fundamentals",
            published=True,
        )
        other = ResourceFactory(name="Learning machines separately", published=True)
        response = client.get('/en/resources/search/?q="machine learning"')
        results = list(response.context["results"])
        assert resource in results
        assert other not in results

    def test_websearch_excluded_term(self, client):
        included = ResourceFactory(name="Python tutorial", published=True)
        excluded = ResourceFactory(name="Python Django tutorial", published=True)
        response = client.get("/en/resources/search/?q=python -django")
        results = list(response.context["results"])
        assert included in results
        assert excluded not in results

    def test_finds_resource_by_component_name(self, client):
        resource = ResourceFactory(name="Unrelated title", published=True)
        ResourceComponentFactory(
            resource=resource,
            name="Kubernetes deployment guide",
            component_url="https://example.com/",
        )
        response = client.get("/en/resources/search/?q=kubernetes")
        assert resource in list(response.context["results"])

    def test_finds_resource_by_author_user_name(self, client):
        resource = ResourceFactory(name="Unrelated title", published=True)
        user = UserFactory(first_name="Hildegard", last_name="Peplau")
        resource.author_users.add(user)
        response = client.get("/en/resources/search/?q=hildegard")
        assert resource in list(response.context["results"])

    def test_finds_resource_by_author_entity_name(self, client):
        resource = ResourceFactory(name="Unrelated title", published=True)
        entity = EntityFactory(name="Oceanic Research Institute")
        resource.author_entities.add(entity)
        response = client.get("/en/resources/search/?q=oceanic")
        assert resource in list(response.context["results"])

    def test_empty_query_returns_no_results(self, client):
        ResourceFactory.create_batch(3, published=True)
        response = client.get("/en/resources/search/?q=")
        assert list(response.context["results"]) == []

    def test_whitespace_only_query_treated_as_empty(self, client):
        ResourceFactory(name="Python tutorial", published=True)
        response = client.get("/en/resources/search/?q=++++")
        assert list(response.context["results"]) == []
        assert response.context["q"] == ""

    def test_no_match_query_returns_empty_results(self, client):
        ResourceFactory(name="Python tutorial", published=True)
        response = client.get("/en/resources/search/?q=xyznonexistentterm")
        assert list(response.context["results"]) == []

    def test_resource_matching_both_search_vector_and_tag_name_appears_once(
        self,
        client,
    ):
        category = ResourceCategoryFactory()
        tag = ResourceTagFactory(category=category, name="Kubernetes")
        resource = ResourceFactory(name="Kubernetes tutorial", published=True)
        resource.tags.add(tag)
        response = client.get("/en/resources/search/?q=kubernetes")
        results = list(response.context["results"])
        assert results.count(resource) == 1

    def test_form_initial_q_matches_query(self, client):
        response = client.get("/en/resources/search/?q=python")
        assert response.context["form"].initial["q"] == "python"

    def test_selected_tag_pks_empty_when_no_tags(self, client):
        response = client.get("/en/resources/search/?q=python")
        assert response.context["selected_tag_pks"] == set()


class TestResourceSearchTagFiltering:
    def test_single_tag_filters_results(self, client):
        category = ResourceCategoryFactory()
        tag = ResourceTagFactory(category=category, name="Year 9")
        other_tag = ResourceTagFactory(category=category, name="Year 10")
        tagged = ResourceFactory(published=True)
        tagged.tags.add(tag)
        other = ResourceFactory(published=True)
        other.tags.add(other_tag)
        response = client.get(f"/en/resources/search/?tag={tag.pk}")
        results = list(response.context["results"])
        assert tagged in results
        assert other not in results

    def test_or_within_category(self, client):
        category = ResourceCategoryFactory()
        tag_a = ResourceTagFactory(category=category, name="Year 9")
        tag_b = ResourceTagFactory(category=category, name="Year 10")
        r_a = ResourceFactory(published=True)
        r_a.tags.add(tag_a)
        r_b = ResourceFactory(published=True)
        r_b.tags.add(tag_b)
        response = client.get(
            f"/en/resources/search/?tag={tag_a.pk}&tag={tag_b.pk}",
        )
        results = list(response.context["results"])
        assert r_a in results
        assert r_b in results

    def test_and_across_categories(self, client):
        c1 = ResourceCategoryFactory()
        c2 = ResourceCategoryFactory()
        tag_c1 = ResourceTagFactory(category=c1, name="Year 9")
        tag_c2 = ResourceTagFactory(category=c2, name="English")
        both = ResourceFactory(published=True)
        both.tags.add(tag_c1, tag_c2)
        only_c1 = ResourceFactory(published=True)
        only_c1.tags.add(tag_c1)
        response = client.get(
            f"/en/resources/search/?tag={tag_c1.pk}&tag={tag_c2.pk}",
        )
        results = list(response.context["results"])
        assert both in results
        assert only_c1 not in results

    def test_unpublished_excluded_when_tag_matches(self, client):
        category = ResourceCategoryFactory()
        tag = ResourceTagFactory(category=category)
        hidden = ResourceFactory(published=False)
        hidden.tags.add(tag)
        response = client.get(f"/en/resources/search/?tag={tag.pk}")
        assert list(response.context["results"]) == []

    def test_combined_query_and_tag_filter(self, client):
        category = ResourceCategoryFactory()
        tag = ResourceTagFactory(category=category)
        match = ResourceFactory(name="Python tutorial", published=True)
        match.tags.add(tag)
        query_only = ResourceFactory(name="Python advanced", published=True)
        tag_only = ResourceFactory(name="Unrelated", published=True)
        tag_only.tags.add(tag)
        response = client.get(
            f"/en/resources/search/?q=python&tag={tag.pk}",
        )
        results = list(response.context["results"])
        assert match in results
        assert query_only not in results
        assert tag_only not in results

    def test_full_text_search_finds_resource_by_tag_name(self, client):
        category = ResourceCategoryFactory(name="Subject")
        tag = ResourceTagFactory(category=category, name="Xyzzy")
        resource = ResourceFactory(name="Unrelated title", published=True)
        resource.tags.add(tag)
        response = client.get("/en/resources/search/?q=xyzzy")
        assert resource in list(response.context["results"])

    def test_categories_in_form(self, client):
        category = ResourceCategoryFactory(name="Year Level")
        ResourceTagFactory(category=category, name="Year 9")
        response = client.get("/en/resources/search/")
        categories = list(response.context["form"].categories)
        assert category in categories

    def test_selected_tag_pks_populated_in_context(self, client):
        category = ResourceCategoryFactory()
        tag = ResourceTagFactory(category=category)
        response = client.get(f"/en/resources/search/?tag={tag.pk}")
        assert tag.pk in response.context["selected_tag_pks"]

    def test_nonexistent_tag_pk_returns_empty_results(self, client):
        ResourceFactory(published=True)
        response = client.get("/en/resources/search/?tag=999999")
        assert response.status_code == HTTPStatus.OK
        assert list(response.context["results"]) == []

    def test_non_numeric_tag_param_ignored(self, client):
        resource = ResourceFactory(name="Python tutorial", published=True)
        response = client.get("/en/resources/search/?q=python&tag=does-not-exist")
        assert response.status_code == HTTPStatus.OK
        assert response.context["selected_tag_pks"] == set()
        assert resource in list(response.context["results"])

    def test_resource_with_multiple_matching_tags_in_category_appears_once(
        self,
        client,
    ):
        category = ResourceCategoryFactory()
        tag_a = ResourceTagFactory(category=category, name="Year 9")
        tag_b = ResourceTagFactory(category=category, name="Year 10")
        resource = ResourceFactory(published=True)
        resource.tags.add(tag_a, tag_b)
        response = client.get(
            f"/en/resources/search/?tag={tag_a.pk}&tag={tag_b.pk}",
        )
        results = list(response.context["results"])
        assert results.count(resource) == 1

    def test_tags_sharing_slug_across_categories_filter_independently(self, client):
        c1 = ResourceCategoryFactory()
        c2 = ResourceCategoryFactory()
        tag_c1 = ResourceTagFactory(category=c1, name="Python")
        tag_c2 = ResourceTagFactory(category=c2, name="Python")
        assert tag_c1.slug == tag_c2.slug
        r_c1 = ResourceFactory(published=True)
        r_c1.tags.add(tag_c1)
        r_c2 = ResourceFactory(published=True)
        r_c2.tags.add(tag_c2)
        response = client.get(f"/en/resources/search/?tag={tag_c1.pk}")
        results = list(response.context["results"])
        assert r_c1 in results
        assert r_c2 not in results

    def test_three_category_and_combination(self, client):
        c1, c2, c3 = (
            ResourceCategoryFactory(),
            ResourceCategoryFactory(),
            ResourceCategoryFactory(),
        )
        tag1 = ResourceTagFactory(category=c1, name="Year 9")
        tag2 = ResourceTagFactory(category=c2, name="English")
        tag3 = ResourceTagFactory(category=c3, name="Beginner")
        all_three = ResourceFactory(published=True)
        all_three.tags.add(tag1, tag2, tag3)
        missing_one = ResourceFactory(published=True)
        missing_one.tags.add(tag1, tag2)
        response = client.get(
            f"/en/resources/search/?tag={tag1.pk}&tag={tag2.pk}&tag={tag3.pk}",
        )
        results = list(response.context["results"])
        assert all_three in results
        assert missing_one not in results


_MEMBERSHIP_PATCH = "ams.resources.views.user_has_active_membership"


class TestResourceVisibilityDownload:
    """Download view gating by visibility level."""

    def _make_file_component(self, visibility):
        resource = ResourceFactory(published=True, visibility=visibility)
        return ResourceComponentFactory(resource=resource, with_file=True)

    def test_public_download_accessible_to_anonymous(self, client, file_storage):
        component = self._make_file_component(Resource.Visibility.PUBLIC)
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND

    def test_access_account_required_denied_to_anonymous(self, client, file_storage):
        component = self._make_file_component(
            Resource.Visibility.ACCESS_ACCOUNT_REQUIRED,
        )
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_access_account_required_allowed_to_authenticated(
        self,
        client,
        file_storage,
    ):
        user = UserFactory()
        client.force_login(user)
        component = self._make_file_component(
            Resource.Visibility.ACCESS_ACCOUNT_REQUIRED,
        )
        response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND

    def test_access_membership_required_denied_to_non_member(
        self,
        client,
        file_storage,
    ):
        user = UserFactory()
        client.force_login(user)
        component = self._make_file_component(
            Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_access_membership_required_allowed_to_member(self, client, file_storage):
        user = UserFactory()
        client.force_login(user)
        component = self._make_file_component(
            Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND

    def test_members_only_download_denied_to_anonymous(self, client, file_storage):
        component = self._make_file_component(Resource.Visibility.MEMBERS_ONLY)
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_members_only_download_allowed_to_member(self, client, file_storage):
        user = UserFactory()
        client.force_login(user)
        component = self._make_file_component(Resource.Visibility.MEMBERS_ONLY)
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get(f"/en/resources/component/{component.pk}/download/")
        assert response.status_code == HTTPStatus.FOUND


class TestResourceVisibilityDetail:
    """Detail view gating: only MEMBERS_ONLY restricts browsing."""

    def test_members_only_detail_denied_to_anonymous(self, client):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get(resource.get_absolute_url())
        assert response.status_code == HTTPStatus.FORBIDDEN
        assert ResourceView.objects.count() == 0

    def test_members_only_detail_denied_to_non_member(self, client):
        user = UserFactory()
        client.force_login(user)
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get(resource.get_absolute_url())
        assert response.status_code == HTTPStatus.FORBIDDEN

    def test_members_only_detail_allowed_to_member(self, client):
        user = UserFactory()
        client.force_login(user)
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get(resource.get_absolute_url())
        assert response.status_code == HTTPStatus.OK

    def test_access_account_required_detail_accessible_to_anonymous(self, client):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.ACCESS_ACCOUNT_REQUIRED,
        )
        response = client.get(resource.get_absolute_url())
        assert response.status_code == HTTPStatus.OK

    def test_access_membership_required_detail_accessible_to_anonymous(self, client):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        response = client.get(resource.get_absolute_url())
        assert response.status_code == HTTPStatus.OK

    def test_can_access_context_false_for_non_member_on_membership_required(
        self,
        client,
    ):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get(resource.get_absolute_url())
        assert response.context["can_access"] is False

    def test_can_access_context_true_for_member_on_membership_required(self, client):
        user = UserFactory()
        client.force_login(user)
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get(resource.get_absolute_url())
        assert response.context["can_access"] is True


class TestResourceVisibilityListing:
    """Home and search views exclude MEMBERS_ONLY resources from non-members."""

    def test_home_hides_members_only_from_non_members(self, client):
        visible = ResourceFactory(published=True, visibility=Resource.Visibility.PUBLIC)
        hidden = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get("/en/resources/")
        resources = list(response.context["resources"])
        assert visible in resources
        assert hidden not in resources

    def test_home_shows_members_only_to_members(self, client):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get("/en/resources/")
        assert resource in list(response.context["resources"])

    def test_home_shows_download_restricted_resources_to_anonymous(self, client):
        r1 = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.ACCESS_ACCOUNT_REQUIRED,
        )
        r2 = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        response = client.get("/en/resources/")
        resources = list(response.context["resources"])
        assert r1 in resources
        assert r2 in resources

    def test_search_hides_members_only_from_non_members(self, client):
        hidden = ResourceFactory(
            name="Hidden resource",
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get("/en/resources/search/?q=hidden")
        assert hidden not in list(response.context["results"])

    def test_search_shows_members_only_to_members(self, client):
        resource = ResourceFactory(
            name="Members resource",
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get("/en/resources/search/?q=members")
        assert resource in list(response.context["results"])

    def test_search_shows_download_restricted_resources_to_anonymous(self, client):
        r1 = ResourceFactory(
            name="Account resource",
            published=True,
            visibility=Resource.Visibility.ACCESS_ACCOUNT_REQUIRED,
        )
        r2 = ResourceFactory(
            name="Membership resource",
            published=True,
            visibility=Resource.Visibility.ACCESS_MEMBERSHIP_REQUIRED,
        )
        response = client.get("/en/resources/search/?q=resource")
        results = list(response.context["results"])
        assert r1 in results
        assert r2 in results


def _record_view(resource, *, days_ago=0):
    view = ResourceView.objects.create(resource=resource)
    if days_ago:
        ResourceView.objects.filter(pk=view.pk).update(
            datetime_viewed=timezone.now() - timedelta(days=days_ago),
        )
    Resource.objects.filter(pk=resource.pk).update(view_count=F("view_count") + 1)


class TestResourceHomeMostViewed:
    def test_section_absent_with_zero_views(self, client):
        ResourceFactory(published=True)
        response = client.get("/en/resources/")
        assert "Most viewed" not in response.content.decode()

    def test_month_and_all_time_present_when_recently_viewed(self, client):
        resource = ResourceFactory(published=True)
        _record_view(resource)
        response = client.get("/en/resources/")
        assert resource in list(response.context["most_viewed_month"])
        assert resource in list(response.context["most_viewed_all_time"])
        assert "Most viewed" in response.content.decode()

    def test_month_excludes_views_older_than_window(self, client):
        resource = ResourceFactory(published=True)
        _record_view(resource, days_ago=31)
        response = client.get("/en/resources/")
        assert resource not in list(response.context["most_viewed_month"])
        assert resource in list(response.context["most_viewed_all_time"])

    def test_month_pill_hidden_when_only_all_time_has_content(self, client):
        resource = ResourceFactory(published=True)
        _record_view(resource, days_ago=31)
        response = client.get("/en/resources/")
        content = response.content.decode()
        assert "This month" not in content
        assert "All time" in content

    def test_ordered_by_recent_views_descending(self, client):
        low = ResourceFactory(published=True)
        high = ResourceFactory(published=True)
        _record_view(low)
        _record_view(high)
        _record_view(high)
        response = client.get("/en/resources/")
        results = list(response.context["most_viewed_month"])
        assert results.index(high) < results.index(low)

    def test_ordered_by_all_time_view_count_descending(self, client):
        low = ResourceFactory(published=True)
        high = ResourceFactory(published=True)
        _record_view(low, days_ago=60)
        _record_view(high, days_ago=60)
        _record_view(high, days_ago=60)
        response = client.get("/en/resources/")
        results = list(response.context["most_viewed_all_time"])
        assert results.index(high) < results.index(low)

    def test_excludes_members_only_from_anonymous(self, client):
        hidden = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        _record_view(hidden)
        with patch(_MEMBERSHIP_PATCH, return_value=False):
            response = client.get("/en/resources/")
        assert hidden not in list(response.context["most_viewed_month"])
        assert hidden not in list(response.context["most_viewed_all_time"])

    def test_includes_members_only_for_members(self, client):
        resource = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )
        _record_view(resource)
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            response = client.get("/en/resources/")
        assert resource in list(response.context["most_viewed_month"])

    def test_multi_component_resource_view_count_not_inflated(self, client):
        resource = ResourceFactory(published=True)
        ResourceComponentFactory(resource=resource)
        ResourceComponentFactory(resource=resource)
        _record_view(resource)
        _record_view(resource)
        _record_view(resource)
        response = client.get("/en/resources/")
        results = list(response.context["most_viewed_month"])
        assert results.count(resource) == 1
        annotated = next(r for r in results if r == resource)
        expected_recent_views = 3
        assert annotated.recent_views == expected_recent_views

    def test_cached_month_ranking_preserves_recent_view_count(
        self,
        client,
        locmem_cache,
    ):
        resource = ResourceFactory(published=True)
        _record_view(resource)
        _record_view(resource)

        client.get("/en/resources/")
        response = client.get("/en/resources/")

        most_viewed = list(response.context["most_viewed_month"])
        assert most_viewed[0] == resource
        expected_views = 2
        assert most_viewed[0].recent_views == expected_views
        assert locmem_cache.get(resource_home_cache_key(is_member=False)) is not None

    def test_home_cache_is_partitioned_by_membership(self, client, locmem_cache):
        hidden = ResourceFactory(
            published=True,
            visibility=Resource.Visibility.MEMBERS_ONLY,
        )

        with patch(_MEMBERSHIP_PATCH, return_value=False):
            nonmember_response = client.get("/en/resources/")
        with patch(_MEMBERSHIP_PATCH, return_value=True):
            member_response = client.get("/en/resources/")

        assert hidden not in list(nonmember_response.context["resources"])
        assert hidden in list(member_response.context["resources"])
        assert locmem_cache.get(resource_home_cache_key(is_member=False)) is not None
        assert locmem_cache.get(resource_home_cache_key(is_member=True)) is not None

    def test_resource_change_invalidates_both_home_cache_variants(
        self,
        client,
        locmem_cache,
        django_capture_on_commit_callbacks,
    ):
        client.get("/en/resources/")
        locmem_cache.set(resource_home_cache_key(is_member=True), {"cached": True}, 60)

        with django_capture_on_commit_callbacks(execute=True):
            ResourceFactory(published=True)

        assert locmem_cache.get(resource_home_cache_key(is_member=False)) is None
        assert locmem_cache.get(resource_home_cache_key(is_member=True)) is None

    def test_component_change_invalidates_both_home_cache_variants(
        self,
        locmem_cache,
        django_capture_on_commit_callbacks,
    ):
        locmem_cache.set(resource_home_cache_key(is_member=False), {"cached": True}, 60)
        locmem_cache.set(resource_home_cache_key(is_member=True), {"cached": True}, 60)
        resource = ResourceFactory(published=True)

        with django_capture_on_commit_callbacks(execute=True):
            ResourceComponentFactory(
                resource=resource,
                component_url="https://example.com/",
            )

        assert locmem_cache.get(resource_home_cache_key(is_member=False)) is None
        assert locmem_cache.get(resource_home_cache_key(is_member=True)) is None

    def test_home_page_query_count(self, client, django_assert_max_num_queries):
        # Several resources, each with multiple components/tags/authors, and
        # views spread across them, so a per-row query (an N+1) shows up as
        # extra queries rather than being indistinguishable from a single
        # prefetch — a 1-resource fixture can't tell the two apart.
        # gradient_start_colour is set on both categories so tags exercise
        # effective_colour's derived (not overridden) path — the one that
        # walks category.tags.all() via _derived_tag_colours — and having
        # two categories with several tags each is what would expose a
        # per-category N+1 if tags__category__tags weren't sharing one
        # ResourceCategory instance across sibling tags.
        category_a = ResourceCategoryFactory(gradient_start_colour="#3a86ff")
        category_b = ResourceCategoryFactory(gradient_start_colour="#ff006e")
        tags_a = ResourceTagFactory.create_batch(3, category=category_a, color="")
        tags_b = ResourceTagFactory.create_batch(3, category=category_b, color="")
        entity = EntityFactory()
        user = UserFactory()
        for i in range(6):
            resource = ResourceFactory(published=True)
            resource.tags.add(tags_a[i % 3], tags_b[i % 3])
            resource.author_entities.add(entity)
            resource.author_users.add(user)
            ResourceComponentFactory(resource=resource)
            ResourceComponentFactory(resource=resource)
            _record_view(resource)
            _record_view(resource)
        # The three sliced lists share one prefetch pass for their combined
        # resources. The tags__category__tags lookup also prevents
        # effective_colour's per-category cached_property from querying once
        # per tag. The ceiling allows for middleware/cache variance while
        # still catching a new per-resource query.
        client.get("/en/resources/")
        cache.delete(resource_home_cache_key(is_member=False))
        cache.delete(resource_home_cache_key(is_member=True))
        with django_assert_max_num_queries(23):
            client.get("/en/resources/")
