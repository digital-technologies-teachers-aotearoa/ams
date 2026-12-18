"""Template filter for rendering editor-supplied HTML safely."""

from django import template
from django.utils.safestring import mark_safe

from ams.utils.html_sanitiser import sanitise_html

register = template.Library()


@register.filter
def sanitize_html(value):
    """Return HTML with only allow-listed tags, attributes, styles and URLs."""
    # nh3 has removed everything outside the allow-list in ams/utils/html_allowlist.
    # nosemgrep: python.django.security.audit.avoid-mark-safe.avoid-mark-safe
    return mark_safe(sanitise_html(value))  # noqa: S308
