from django.contrib import admin

from ams.entities.models import Entity
from ams.utils.admin import HTTPS_URL_FIELD_OVERRIDES


@admin.register(Entity)
class EntityAdmin(admin.ModelAdmin):
    formfield_overrides = HTTPS_URL_FIELD_OVERRIDES
    list_display = ("name", "url")
    search_fields = ("name",)
