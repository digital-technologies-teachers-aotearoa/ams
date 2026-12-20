import re
from html import unescape
from http import HTTPStatus

import pytest
from django.urls import reverse
from wagtail.models import Page
from wagtail.models import Site

from ams.cms.models import AssociationSettings
from ams.cms.models import ContentPage
from ams.cms.models import HomePage
from ams.events.tests.factories import EventFactory
from ams.events.tests.factories import LocationFactory
from ams.resources.tests.factories import ResourceFactory
from ams.users.tests.factories import UserFactory

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("locmem_cache"),
]


def get_title(response):
    """Return the page's title as a browser shows it."""
    titles = re.findall(
        r"<title>(.*?)</title>",
        response.text.split("</head>")[0],
        re.S,
    )
    assert len(titles) == 1
    return " ".join(unescape(titles[0]).split())


@pytest.fixture(autouse=True)
def association(wagtail_site):
    association_settings = AssociationSettings.for_site(wagtail_site)
    association_settings.association_short_name = "ABC"
    association_settings.save()


@pytest.fixture
def home_page(wagtail_site):
    home_page = HomePage(title="Home", slug="title-test-home")
    Page.get_first_root_node().add_child(instance=home_page)
    wagtail_site.root_page = home_page
    wagtail_site.save()
    Site.clear_site_root_paths_cache()
    return home_page


class TestCmsPages:
    @pytest.mark.parametrize(
        ("seo_title", "expected"),
        [
            pytest.param("", "ABC", id="association-name"),
            pytest.param("ABC, for teachers", "ABC, for teachers", id="title-tag"),
        ],
    )
    def test_home_page(self, client, home_page, seo_title, expected):
        home_page.seo_title = seo_title
        home_page.save()

        response = client.get(home_page.url)

        assert get_title(response) == expected

    @pytest.mark.parametrize(
        ("title", "seo_title", "expected"),
        [
            pytest.param("About us", "", "About us | ABC", id="page-title"),
            pytest.param("About us", "Our team", "Our team | ABC", id="title-tag"),
            pytest.param("</title>Q&A", "", "</title>Q&A | ABC", id="escaped"),
        ],
    )
    def test_content_page(self, client, home_page, title, seo_title, expected):
        page = ContentPage(title=title, seo_title=seo_title, slug="about")
        home_page.add_child(instance=page)

        response = client.get(page.url)

        assert get_title(response) == expected


class TestDjangoPages:
    @pytest.mark.parametrize(
        ("url_name", "expected"),
        [
            pytest.param("events:home", "Events | ABC", id="events-home"),
            pytest.param(
                "events:upcoming",
                "Upcoming events | ABC",
                id="events-upcoming",
            ),
            pytest.param("events:past", "Past events | ABC", id="events-past"),
            pytest.param("resources:home", "Resources | ABC", id="resources-home"),
            pytest.param(
                "resources:search",
                "Search resources | ABC",
                id="resources-search",
            ),
            pytest.param("account_login", "Sign In | ABC", id="sign-in"),
        ],
    )
    def test_public_page(self, client, url_name, expected):
        response = client.get(reverse(url_name))

        assert get_title(response) == expected

    @pytest.mark.parametrize(
        ("factory", "kwargs"),
        [
            pytest.param(EventFactory, {"published": True}, id="event"),
            pytest.param(LocationFactory, {}, id="location"),
            pytest.param(ResourceFactory, {"published": True}, id="resource"),
        ],
    )
    def test_detail_page(self, client, factory, kwargs):
        instance = factory(name="Teachers' hui", **kwargs)

        response = client.get(instance.get_absolute_url())

        assert get_title(response) == "Teachers' hui | ABC"

    def test_account_page(self, client):
        client.force_login(UserFactory())

        response = client.get(reverse("mfa_index"))

        assert get_title(response) == "Two-Factor Authentication | ABC"

    def test_error_page(self, client):
        response = client.get("/en/missing/")

        assert response.status_code == HTTPStatus.NOT_FOUND
        assert get_title(response) == "Page not found | ABC"
