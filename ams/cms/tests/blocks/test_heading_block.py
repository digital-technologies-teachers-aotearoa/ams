"""Tests for HeadingBlock."""

import pytest

from ams.cms.blocks.heading_block import HeadingBlock


def _render(size, alignment="left", heading_text="Heading"):
    block = HeadingBlock()
    value = block.to_python(
        {"heading_text": heading_text, "size": size, "alignment": alignment},
    )
    return block.render(value)


class TestHeadingBlock:
    """Test the HeadingBlock rendering."""

    @pytest.mark.parametrize(
        "size",
        [
            pytest.param("h2", id="h2"),
            pytest.param("h3", id="h3"),
            pytest.param("h4", id="h4"),
        ],
    )
    def test_renders_selected_heading_size(self, size):
        """Test that each allowed size renders as that heading element."""
        rendered = _render(size)

        assert f"<{size} " in rendered
        assert f"</{size}>" in rendered

    @pytest.mark.parametrize(
        "size",
        [
            pytest.param("", id="blank"),
            pytest.param("h1", id="unsupported-tag"),
            pytest.param("h2 onclick=alert(1)", id="attribute-injection"),
        ],
    )
    def test_unexpected_size_falls_back_to_h2(self, size):
        """Test that a blank or unexpected size renders as h2, never interpolated."""
        rendered = _render(size)

        assert "<h2 " in rendered
        assert "</h2>" in rendered
        assert "onclick" not in rendered
        assert "<h1" not in rendered
        assert "<>" not in rendered

    def test_center_alignment(self):
        """Test that center alignment adds the text-center class."""
        rendered = _render("h3", alignment="center")

        assert "text-center" in rendered
        assert "text-start" not in rendered

    def test_left_alignment(self):
        """Test that left alignment adds the text-start class."""
        rendered = _render("h3", alignment="left")

        assert "text-start" in rendered
        assert "text-center" not in rendered

    def test_heading_text_is_escaped(self):
        """Test that heading text is HTML-escaped."""
        rendered = _render("h2", heading_text="<script>alert(1)</script>")

        assert "<script>" not in rendered
        assert "&lt;script&gt;" in rendered
