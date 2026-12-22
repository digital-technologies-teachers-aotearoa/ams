"""Shared Django admin helpers."""

from django.contrib import admin
from django.contrib import messages
from django.contrib.admin.utils import unquote
from django.db import models
from django.utils.translation import gettext as _
from modeltranslation.fields import TranslationField
from tinymce.models import HTMLField

from ams.utils.html_sanitiser import find_removed_content

# Use as an admin's formfield_overrides, so links typed without a scheme become HTTPS.
# TODO: remove in Django 6.0, where this is the default.
HTTPS_URL_FIELD_OVERRIDES = {models.URLField: {"assume_scheme": "https"}}


def _stored_html_fields(model):
    """HTML fields as stored: per-language columns rather than the base field."""
    fields = [f for f in model._meta.fields if isinstance(f, HTMLField)]  # noqa: SLF001
    translated = {
        f.translated_field.name for f in fields if isinstance(f, TranslationField)
    }
    return [f for f in fields if f.name not in translated]


class SanitisedHtmlWarningMixin(admin.ModelAdmin):
    """Warn editors who open a record whose stored HTML would lose content.

    Covers records saved before the HTML validator existed, so they get fixed
    the next time someone looks at them.
    """

    def change_view(self, request, object_id, form_url="", extra_context=None):
        if request.method == "GET":
            obj = self.get_object(request, unquote(object_id))
            # Checked here because super() only denies access after this point.
            if obj is not None and self.has_view_permission(request, obj):
                self._warn_about_removed_html(request, obj)
        return super().change_view(request, object_id, form_url, extra_context)

    def _warn_about_removed_html(self, request, obj):
        records = [obj]
        for inline in self.get_inline_instances(request, obj):
            if not _stored_html_fields(inline.model):
                continue
            formset = inline.get_formset(request, obj)(
                instance=obj,
                queryset=inline.get_queryset(request),
            )
            records.extend(formset.get_queryset())
        for record in records:
            for field in _stored_html_fields(type(record)):
                removed = find_removed_content(getattr(record, field.attname))
                if removed:
                    messages.warning(
                        request,
                        _(
                            "“%(field)s” of “%(record)s” has content that will be "
                            "removed when displayed: %(items)s. Please edit it and "
                            "remove them.",
                        )
                        % {
                            "field": field.verbose_name,
                            "record": record,
                            "items": "; ".join(removed),
                        },
                    )
