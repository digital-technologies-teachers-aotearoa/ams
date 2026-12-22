from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

from django.conf import settings
from django.urls import reverse

if TYPE_CHECKING:
    from django.http import HttpRequest

CSP_HEADER = "Content-Security-Policy"


class ContentSecurityPolicyMiddleware:
    """
    Limit what a page can load and run, so injected content can't run scripts.

    How it works:
    - Scripts must come from this website or `settings.CSP_SCRIPT_SRC`, or carry the
      request's nonce. `theme_html` adds the nonce to administrators' custom HTML.
    - The Wagtail admin relies on inline scripts, so it allows them and has no nonce
      (browsers ignore 'unsafe-inline' when there is one).
    - The Django admin's language tabs load jQuery UI from another website, so only the
      Django admin allows that one file.
    - Styles, images, fonts and embeds are allowed from any HTTPS website, as
      administrators can add these through the theme and CMS.
    - Responses that already have a policy, such as Wagtail documents, keep it.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        if request.path.startswith(reverse("wagtailadmin_home")):
            script_sources = ["'unsafe-inline'"]
        else:
            nonce = secrets.token_urlsafe(16)
            request.csp_nonce = nonce  # type: ignore[attr-defined]
            script_sources = [f"'nonce-{nonce}'"]
            if request.path.startswith(reverse("admin:index")):
                script_sources.append(settings.JQUERY_UI_URL)
        response = self.get_response(request)
        response.headers.setdefault(CSP_HEADER, self._build_policy(script_sources))
        return response

    def _build_policy(self, script_sources: list[str]) -> str:
        directives = {
            "default-src": ["'self'"],
            "script-src": ["'self'", *script_sources, *settings.CSP_SCRIPT_SRC],
            "style-src": ["'self'", "'unsafe-inline'", "https:"],
            "img-src": ["'self'", "data:", "blob:", "https:"],
            "font-src": ["'self'", "data:", "https:"],
            "media-src": ["'self'", "https:"],
            "frame-src": ["'self'", "https:"],
            "connect-src": ["'self'", "https:"],
            "object-src": ["'none'"],
            "base-uri": ["'self'"],
            # Logging in can redirect to the forum, which browsers also check
            "form-action": ["'self'", settings.DISCOURSE_REDIRECT_DOMAIN or ""],
        }
        return "; ".join(
            f"{name} {' '.join(filter(None, sources))}"
            for name, sources in directives.items()
        )
