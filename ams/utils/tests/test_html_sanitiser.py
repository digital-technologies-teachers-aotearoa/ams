"""Tests for reporting what HTML sanitising would remove."""

import pytest
from django.conf import settings
from django.core.exceptions import ValidationError

from ams.utils.html_allowlist import ALLOWED_TAGS
from ams.utils.html_sanitiser import find_removed_content
from ams.utils.html_sanitiser import validate_display_safe_html


class TestFindRemovedContent:
    @pytest.mark.parametrize(
        ("html", "expected"),
        [
            pytest.param(
                "<p>Hi</p><script>alert(1)</script>",
                "<script> element",
                id="script",
            ),
            pytest.param(
                '<iframe src="https://www.youtube.com/embed/x"></iframe>',
                "<iframe>",
                id="iframe",
            ),
            pytest.param(
                '<form action="/x"><input name="a"></form>',
                "<form> element",
                id="form",
            ),
            pytest.param("<svg><circle r='1'/></svg>", "<svg> element", id="svg"),
            pytest.param(
                '<p onclick="alert(1)">Hi</p>',
                "“onclick” attribute on <p>",
                id="event-handler",
            ),
            pytest.param(
                '<a href="javascript:alert(1)">x</a>',
                "“javascript:alert(1)” in “href” on <a>",
                id="javascript-url",
            ),
            pytest.param(
                '<img src="data:image/png;base64,AAAA" alt="">',
                "“data:image/png;base64,AAAA” in “src” on <img>",
                id="data-url",
            ),
            pytest.param(
                '<a href="http://[bad">x</a>',
                "“http://[bad” in “href” on <a>",
                id="malformed-url",
            ),
            pytest.param(
                '<a href="https://exa mple.com/">x</a>',
                "“https://exa mple.com/”",
                id="url-with-space",
            ),
            pytest.param(
                '<p style="position: fixed; top: 0">Overlay</p>',
                "“position” style",
                id="position-style",
            ),
            pytest.param(
                '<div style="z-index:99">x</div>',
                "“z-index” style",
                id="z-index-style",
            ),
        ],
    )
    def test_reports_visible_or_unsafe_removals(self, html, expected):
        removed = find_removed_content(html)

        assert any(expected in item for item in removed), removed

    @pytest.mark.parametrize(
        "html",
        [
            pytest.param('<p class="MsoNormal">Pasted</p>', id="class-attribute"),
            pytest.param(
                '<p style="font-family: Calibri; margin: 0">Pasted</p>',
                id="font-and-margin-styles",
            ),
            pytest.param('<p lang="en-NZ">Pasted</p>', id="lang-attribute"),
            pytest.param("<p>Word<o:p></o:p> <font>text</font></p>", id="word-markup"),
            pytest.param(
                '<p style="text-align: center;"><strong>Bold</strong></p>',
                id="allowed-formatting",
            ),
            pytest.param(
                '<a href="https://example.com/" target="_blank">Link</a>',
                id="external-link",
            ),
            pytest.param(
                '<a href="/en/events/">Relative</a> <a href="mailto:a@b.nz">Mail</a>',
                id="relative-and-mailto-links",
            ),
            pytest.param('<img src="https://example.com/a.png" alt="A">', id="image"),
            pytest.param(
                "<table><tbody><tr><td>Cell</td></tr></tbody></table>",
                id="table",
            ),
        ],
    )
    def test_ignores_cosmetic_removals_and_allowed_content(self, html):
        assert find_removed_content(html) == []

    @pytest.mark.parametrize(
        "value",
        [pytest.param(None, id="none"), pytest.param("", id="empty-string")],
    )
    def test_empty_values(self, value):
        assert find_removed_content(value) == []

    def test_long_urls_are_truncated(self):
        html = f'<img src="data:image/png;base64,{"A" * 5000}" alt="">'

        [item] = find_removed_content(html)

        assert "“data:image/png;base64,AAA" in item
        assert "…” in “src” on <img>" in item

    def test_each_problem_reported_once(self):
        html = "<script>a</script><script>b</script>"

        assert find_removed_content(html) == ["<script> element"]


class TestValidateDisplaySafeHtml:
    def test_accepts_allowed_html(self):
        validate_display_safe_html("<p><em>Fine</em></p>")

    def test_message_lists_what_to_remove(self):
        with pytest.raises(ValidationError) as exc_info:
            validate_display_safe_html(
                '<p onclick="x()" style="position:fixed">Hi</p><iframe></iframe>',
            )

        message = exc_info.value.messages[0]
        assert message.startswith("These will be removed when displayed: ")
        assert "<iframe> element" in message
        assert "“onclick” attribute on <p>" in message
        assert "“position” style" in message
        assert message.endswith("Please remove them.")
        assert exc_info.value.code == "unsafe_html"


class TestTinymceConfig:
    """The editor is configured from the same allow-list the server enforces."""

    def test_embed_and_anchor_plugins_removed(self):
        plugins = str(settings.TINYMCE_DEFAULT_CONFIG["plugins"]).split(",")

        assert "media" not in plugins
        assert "anchor" not in plugins

    def test_valid_elements_cover_exactly_the_allowed_tags(self):
        elements = str(settings.TINYMCE_DEFAULT_CONFIG["valid_elements"]).split(",")
        tags = {e.split("[")[0] for e in elements if not e.startswith("@")}

        assert tags == ALLOWED_TAGS

    def test_pasted_images_disabled(self):
        assert settings.TINYMCE_DEFAULT_CONFIG["paste_data_images"] is False
