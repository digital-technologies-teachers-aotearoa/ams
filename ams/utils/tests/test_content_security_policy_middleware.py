import pytest
from django.http import HttpResponse
from django.test import RequestFactory
from django.test import override_settings

from ams.utils.middleware.content_security_policy import ContentSecurityPolicyMiddleware


def _get(path="/en/", response=None):
    request = RequestFactory().get(path)
    middleware = ContentSecurityPolicyMiddleware(
        lambda _request: response or HttpResponse(),
    )
    policy = middleware(request).headers["Content-Security-Policy"]
    directives = dict(part.split(" ", 1) for part in policy.split("; ") if " " in part)
    return request, directives


@pytest.fixture(autouse=True)
def _csp_settings():
    with override_settings(CSP_SCRIPT_SRC=[], DISCOURSE_REDIRECT_DOMAIN=None):
        yield


class TestContentSecurityPolicyMiddleware:
    def test_only_own_scripts_and_nonce_allowed(self):
        request, directives = _get()

        assert directives["script-src"] == f"'self' 'nonce-{request.csp_nonce}'"
        assert directives["object-src"] == "'none'"
        assert directives["base-uri"] == "'self'"
        assert directives["form-action"] == "'self'"

    def test_django_admin_also_allows_jquery_ui(self, settings):
        request, directives = _get("/admin/events/event/add/")

        assert directives["script-src"] == (
            f"'self' 'nonce-{request.csp_nonce}' {settings.JQUERY_UI_URL}"
        )

    def test_nonce_differs_between_requests(self):
        first, _ = _get()
        second, _ = _get()

        assert first.csp_nonce != second.csp_nonce

    def test_wagtail_admin_allows_inline_scripts_without_a_nonce(self):
        request, directives = _get("/cms/pages/")

        assert directives["script-src"] == "'self' 'unsafe-inline'"
        assert not hasattr(request, "csp_nonce")

    @override_settings(CSP_SCRIPT_SRC=["https://analytics.example.com"])
    def test_extra_script_sources(self):
        _, directives = _get()

        assert directives["script-src"].endswith(" https://analytics.example.com")

    @override_settings(DISCOURSE_REDIRECT_DOMAIN="https://forum.example.com")
    def test_forms_can_redirect_to_the_forum(self):
        _, directives = _get()

        assert directives["form-action"] == "'self' https://forum.example.com"

    def test_existing_policy_is_kept(self):
        response = HttpResponse(headers={"Content-Security-Policy": "default-src x"})

        _, directives = _get(response=response)

        assert directives == {"default-src": "x"}
