"""Tests for the sanitize_html template filter."""

import pytest
from django.template import Context
from django.template import Template

from ams.utils.templatetags.sanitize import sanitize_html


def _render(value):
    return Template("{% load sanitize %}{{ value|sanitize_html }}").render(
        Context({"value": value}),
    )


class TestSanitizeHtml:
    """Test that editor HTML keeps its formatting but loses anything executable."""

    @pytest.mark.parametrize(
        "html",
        [
            pytest.param(
                "<p>Text with <strong>bold</strong>, <em>italic</em> and <u>u</u></p>",
                id="inline-formatting",
            ),
            pytest.param(
                "<h2>Heading</h2><h3>Sub</h3><pre>code</pre><blockquote>q</blockquote>",
                id="headings-and-blocks",
            ),
            pytest.param("<ul><li>one</li></ul><ol><li>two</li></ol>", id="lists"),
            pytest.param(
                '<img src="https://example.com/a.png" alt="A" width="100" height="50">',
                id="image",
            ),
            pytest.param(
                '<table><tbody><tr><td colspan="2">Cell</td></tr></tbody></table>',
                id="table",
            ),
        ],
    )
    def test_keeps_editor_formatting(self, html):
        assert _render(html) == html

    @pytest.mark.parametrize(
        ("html", "expected"),
        [
            pytest.param(
                '<p style="text-align: center;">Centred</p>',
                '<p style="text-align:center">Centred</p>',
                id="text-align",
            ),
            pytest.param(
                '<span style="background-color: #fbeeb8;">Highlighted</span>',
                '<span style="background-color:#fbeeb8">Highlighted</span>',
                id="background-color",
            ),
            pytest.param(
                '<p style="padding-left: 40px;">Indented</p>',
                '<p style="padding-left:40px">Indented</p>',
                id="padding-left",
            ),
        ],
    )
    def test_keeps_allowed_inline_styles(self, html, expected):
        """Test allowed styles survive; nh3 normalises their whitespace."""
        assert _render(html) == expected

    def test_keeps_links_and_adds_rel(self):
        rendered = _render('<a href="https://example.com/" target="_blank">Link</a>')

        assert 'href="https://example.com/"' in rendered
        assert 'target="_blank"' in rendered
        assert 'rel="noopener noreferrer"' in rendered

    def test_keeps_relative_and_mailto_links(self):
        assert 'href="/en/events/"' in _render('<a href="/en/events/">Events</a>')
        assert 'href="mailto:a@b.nz"' in _render('<a href="mailto:a@b.nz">Mail</a>')

    @pytest.mark.parametrize(
        ("html", "forbidden"),
        [
            pytest.param("<p>Hi</p><script>alert(1)</script>", "alert(1)", id="script"),
            pytest.param(
                '<img src="x" onerror="alert(1)">',
                "onerror",
                id="event-handler",
            ),
            pytest.param(
                '<a href="javascript:alert(1)">x</a>',
                "javascript:",
                id="javascript-url",
            ),
            pytest.param(
                '<a href="data:text/html,<script>alert(1)</script>">x</a>',
                "data:",
                id="data-url",
            ),
            pytest.param(
                '<iframe src="https://evil.example/"></iframe>',
                "iframe",
                id="iframe",
            ),
            pytest.param(
                "<style>body{display:none}</style>",
                "display",
                id="style-element",
            ),
            pytest.param(
                '<p style="position: fixed; z-index: 9999;">Overlay</p>',
                "position",
                id="positioning-styles",
            ),
            pytest.param('<svg onload="alert(1)"></svg>', "svg", id="svg"),
            pytest.param(
                '<form action="https://evil.example/"><input></form>',
                "form",
                id="form",
            ),
            pytest.param(
                '<p id="actionModal">Clobber</p>',
                "actionModal",
                id="id-attribute",
            ),
        ],
    )
    def test_removes_unsafe_content(self, html, forbidden):
        assert forbidden not in _render(html)

    def test_output_is_not_escaped_again(self):
        assert _render("<p>Hi</p>") == "<p>Hi</p>"

    @pytest.mark.parametrize(
        "value",
        [pytest.param(None, id="none"), pytest.param("", id="empty-string")],
    )
    def test_empty_values_render_nothing(self, value):
        assert sanitize_html(value) == ""
