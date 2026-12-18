"""Tests for the site footer's admin-editable content."""

import pytest
from django.core.cache import cache
from django.test import Client
from wagtail.models import Page
from wagtailmenus.models import FlatMenu

from ams.cms.models import AssociationSettings
from ams.cms.models import ContentPage
from ams.cms.models import HomePage


@pytest.mark.django_db
class TestFooter:
    def setup_method(self):
        cache.clear()
        self.homepage = HomePage.objects.first()
        if not self.homepage:
            root = Page.get_first_root_node()
            self.homepage = HomePage(title="Home", slug="home")
            root.add_child(instance=self.homepage)
            self.homepage.save()
        self.page = ContentPage(title="About", slug="about-footer-test")
        self.homepage.add_child(instance=self.page)
        self.page.save_revision().publish()
        self.site = self.page.get_site()
        self.client = Client()

    def teardown_method(self):
        cache.clear()

    def test_footer_text_expands_internal_page_links(self):
        """Test rich text internal links render as real URLs, not linktype tags."""
        association_settings = AssociationSettings.for_site(self.site)
        association_settings.footer_text = (
            f'<p>See <a linktype="page" id="{self.page.pk}">about</a></p>'
        )
        association_settings.save()

        content = self.client.get(self.page.url).content.decode()

        assert f'<a href="{self.page.url}">about</a>' in content
        assert "linktype" not in content

    def test_footer_menu_heading_is_escaped(self):
        """Test a flat menu heading is output as text, not HTML."""
        FlatMenu.objects.create(
            site=self.site,
            handle="footer-1",
            title="Footer 1",
            heading="<b>Links</b>",
        )

        content = self.client.get(self.page.url).content.decode()

        assert "&lt;b&gt;Links&lt;/b&gt;" in content
        assert "<b>Links</b>" not in content
