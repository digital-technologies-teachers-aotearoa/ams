"""Sanitise editor HTML and explain to editors what sanitising would remove."""

from collections import Counter

import nh3
from bs4 import BeautifulSoup
from django.core.exceptions import ValidationError
from django.utils.text import Truncator
from django.utils.translation import gettext as _

from ams.utils.html_allowlist import ALLOWED_ATTRIBUTES
from ams.utils.html_allowlist import ALLOWED_STYLE_PROPERTIES
from ams.utils.html_allowlist import ALLOWED_TAGS
from ams.utils.html_allowlist import ALLOWED_URL_SCHEMES
from ams.utils.html_allowlist import REPORTED_STYLE_PROPERTIES
from ams.utils.html_allowlist import REPORTED_TAGS

URL_ATTRIBUTES = {"href", "src"}
# Long enough to recognise a link, short enough for a data: URL.
MAX_REPORTED_URL_LENGTH = 60


def sanitise_html(value):
    """Return the HTML with only allow-listed tags, attributes, styles and URLs."""
    if not value:
        return ""
    return nh3.clean(
        str(value),
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        filter_style_properties=ALLOWED_STYLE_PROPERTIES,
        url_schemes=ALLOWED_URL_SCHEMES,
    )


def _reportable_features(html):
    """Count the parts of the HTML whose removal an editor should be told about."""
    features: Counter[tuple[str, ...]] = Counter()
    for element in BeautifulSoup(html, "html.parser").find_all():
        tag = element.name
        if tag in REPORTED_TAGS:
            features["tag", tag] += 1
            continue
        for attribute, value in element.attrs.items():
            if attribute.startswith("on"):
                features["event", attribute, tag] += 1
            elif attribute in URL_ATTRIBUTES:
                features["url", attribute, tag, str(value)] += 1
            elif attribute == "style":
                for declaration in str(value).split(";"):
                    prop = declaration.partition(":")[0].strip().lower()
                    if prop in REPORTED_STYLE_PROPERTIES:
                        features["style", prop] += 1
    return features


def _describe(feature):
    kind = feature[0]
    if kind == "tag":
        return _("<%(tag)s> element") % {"tag": feature[1]}
    if kind == "event":
        return _("“%(attribute)s” attribute on <%(tag)s>") % {
            "attribute": feature[1],
            "tag": feature[2],
        }
    if kind == "url":
        _kind, attribute, tag, url = feature
        return _("“%(url)s” in “%(attribute)s” on <%(tag)s>") % {
            "url": Truncator(url.strip()).chars(MAX_REPORTED_URL_LENGTH),
            "attribute": attribute,
            "tag": tag,
        }
    return _("“%(property)s” style") % {"property": feature[1]}


def find_removed_content(value):
    """Describe what sanitising would remove that an editor should know about.

    Compares the HTML with nh3's actual output, so only real removals are
    reported. Cosmetic removals (e.g. class attributes) are not reported.
    """
    if not value:
        return []
    removed = _reportable_features(str(value)) - _reportable_features(
        sanitise_html(value),
    )
    return sorted({_describe(feature) for feature in removed})


def validate_display_safe_html(value):
    """Reject HTML that would lose visible or unsafe content when displayed."""
    removed = find_removed_content(value)
    if removed:
        raise ValidationError(
            _(
                "These will be removed when displayed: %(items)s. Please remove them.",
            ),
            code="unsafe_html",
            params={"items": "; ".join(removed)},
        )
