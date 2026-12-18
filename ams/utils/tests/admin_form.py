"""Build admin change-form POST data from the rendered page, as a browser would."""

import re

from bs4 import BeautifulSoup
from bs4 import Tag


def change_form_data(response):
    """Return the submitted values of the admin change form in ``response``."""
    soup = BeautifulSoup(response.content, "html.parser")
    form = soup.find("form", id=re.compile(r"_form$"))
    assert isinstance(form, Tag)
    data: dict[str, str] = {}
    lists: dict[str, list[str]] = {}
    for field in form.find_all(["input", "select", "textarea"]):
        name = str(field.get("name") or "")
        if not name or field.get("type") in ("submit", "button", "file"):
            continue
        if field.name == "textarea":
            data[name] = field.text
        elif field.name == "select":
            selected = field.find_all("option", selected=True)
            values = [str(o.get("value", o.text)) for o in selected]
            if field.has_attr("multiple"):
                lists[name] = values
            elif values:
                data[name] = values[0]
        elif field.get("type") in ("checkbox", "radio"):
            if field.has_attr("checked"):
                lists.setdefault(name, []).append(str(field.get("value", "on")))
        else:
            data[name] = str(field.get("value", ""))
    return {**data, **lists}
