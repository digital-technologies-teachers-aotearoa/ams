import pytest
from django import forms
from django.contrib import admin

from ams.entities.models import Entity
from ams.events.models import Event
from ams.events.models import Session
from ams.resources.models import ResourceComponent


@pytest.mark.parametrize(
    ("registered_model", "model", "field_name"),
    [
        pytest.param(Entity, Entity, "url", id="entity"),
        pytest.param(Event, Event, "registration_link", id="event"),
        pytest.param(Event, Session, "url", id="event-session"),
        pytest.param(
            ResourceComponent.resource.field.related_model,
            ResourceComponent,
            "component_url",
            id="resource-component",
        ),
    ],
)
def test_links_without_a_scheme_become_https(rf, registered_model, model, field_name):
    model_admin = admin.site.get_model_admin(registered_model)
    if model is not registered_model:
        inline = next(i for i in model_admin.inlines if i.model is model)
        model_admin = inline(registered_model, admin.site)

    field = model_admin.formfield_for_dbfield(
        model._meta.get_field(field_name),  # noqa: SLF001
        request=rf.get("/"),
    )

    assert isinstance(field, forms.URLField)
    assert field.clean("example.com") == "https://example.com"
