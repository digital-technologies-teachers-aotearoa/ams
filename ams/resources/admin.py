from django import forms
from django.conf import settings
from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin
from modeltranslation.admin import TranslationStackedInline
from modeltranslation.admin import TranslationTabularInline

from ams.resources.models import Resource
from ams.resources.models import ResourceCategory
from ams.resources.models import ResourceComponent
from ams.resources.models import ResourceTag
from ams.utils.admin import HTTPS_URL_FIELD_OVERRIDES
from ams.utils.admin import SanitisedHtmlWarningMixin


class ResourcesFeatureFlagMixin:
    """Hides resources admin when RESOURCES_ENABLED is False."""

    def has_module_permission(self, request):
        if settings.RESOURCES_ENABLED:
            return super().has_module_permission(request)
        return False

    def has_add_permission(self, request):
        if settings.RESOURCES_ENABLED:
            return super().has_add_permission(request)
        return False

    def has_change_permission(self, request, obj=None):
        if settings.RESOURCES_ENABLED:
            return super().has_change_permission(request, obj)
        return False

    def has_view_permission(self, request, obj=None):
        if settings.RESOURCES_ENABLED:
            return super().has_view_permission(request, obj)
        return False


class ResourceForm(forms.ModelForm):
    class Meta:
        model = Resource
        fields = "__all__"  # noqa: DJ007

    def clean(self):
        cleaned_data = super().clean()
        author_entities = cleaned_data.get("author_entities")
        author_users = cleaned_data.get("author_users")
        entity_count = author_entities.count() if author_entities is not None else 0
        user_count = author_users.count() if author_users is not None else 0
        if entity_count + user_count == 0:
            raise forms.ValidationError(
                _("At least one author (entity or user) must be listed."),
            )
        return cleaned_data


class ResourceComponentInline(TranslationStackedInline):
    formfield_overrides = HTTPS_URL_FIELD_OVERRIDES
    model = ResourceComponent
    fk_name = "resource"
    extra = 1
    fieldsets = (
        (None, {"fields": ("name",)}),
        (
            _("Item"),
            {
                "fields": ("component_url", "component_file", "component_resource"),
                "description": _(
                    "Only one of the following fields must be filled for "
                    "each component.",
                ),
            },
        ),
    )


@admin.register(Resource)
class ResourceAdmin(
    ResourcesFeatureFlagMixin,
    SanitisedHtmlWarningMixin,
    TabbedTranslationAdmin,
):
    form = ResourceForm
    inlines = [ResourceComponentInline]
    list_display = (
        "name",
        "datetime_added",
        "datetime_updated",
        "published",
        "visibility",
        "view_count",
    )
    list_filter = ("published",)
    search_fields = ("name",)
    filter_horizontal = ("author_entities", "author_users", "tags")
    readonly_fields = ("view_count",)
    fieldsets = (
        (None, {"fields": ("name", "description", "thumbnail")}),
        (
            _("Ownership"),
            {
                "description": _(
                    "Resources can be owned by both users and entities.",
                ),
                "fields": ("author_entities", "author_users"),
            },
        ),
        (_("Tags"), {"fields": ("tags",)}),
        (
            _("Visibility"),
            {
                "fields": ("published", "visibility"),
            },
        ),
        (_("Statistics"), {"fields": ("view_count",)}),
    )


class ResourceTagInline(TranslationTabularInline):
    model = ResourceTag
    extra = 1
    fields = ("name", "abbreviation", "color", "order")


@admin.register(ResourceCategory)
class ResourceCategoryAdmin(ResourcesFeatureFlagMixin, TabbedTranslationAdmin):
    list_display = ("name", "order")
    search_fields = ("name",)
    inlines = [ResourceTagInline]
    fieldsets = (
        (None, {"fields": ("name", "order")}),
        (
            _("Tag colours"),
            {
                "description": _(
                    "Tags without their own colour are coloured automatically, "
                    "spread along a gradient from the start to the end colour "
                    "in the tags' display order. Set an end colour to fade "
                    "between two colours (e.g. light to dark, or yellow to "
                    "red); leave it blank to use one flat colour for every "
                    "tag. Leave the start colour blank to disable automatic "
                    "colouring entirely for tags that should always be "
                    "coloured by hand (see the Colour field on each tag).",
                ),
                "fields": ("gradient_start_colour", "gradient_end_colour", "tag_style"),
            },
        ),
    )


@admin.register(ResourceTag)
class ResourceTagAdmin(ResourcesFeatureFlagMixin, TabbedTranslationAdmin):
    list_display = ("name", "category", "abbreviation", "order")
    list_filter = ("category",)
    search_fields = ("name",)
