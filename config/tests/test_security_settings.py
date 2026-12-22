import json
import os
import subprocess
import sys

from config.tests.test_email_esp_settings import REQUIRED_PRODUCTION_ENV

PROBE_SCRIPT = (
    "import json\n"
    "from django.conf import settings\n"
    "print(json.dumps({\n"
    '    "HSTS": settings.SECURE_HSTS_SECONDS,\n'
    '    "CSP_SCRIPT_SRC": settings.CSP_SCRIPT_SRC,\n'
    '    "MIDDLEWARE": settings.MIDDLEWARE,\n'
    "}))\n"
)


def test_production_security_settings():
    # Run in a subprocess for the reasons given in test_email_esp_settings.py
    env = {
        **os.environ,
        **REQUIRED_PRODUCTION_ENV,
        "MAILGUN_API_KEY": "test-key",
        "MAILGUN_DOMAIN": "test.mailgun.org",
        "DJANGO_CSP_SCRIPT_SRC": "https://a.example.com,https://b.example.com",
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
    }

    result = subprocess.run(  # noqa: S603 - fixed argv, no shell, no untrusted input
        [sys.executable, "-c", PROBE_SCRIPT],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["HSTS"] == 60 * 60 * 24 * 365
    assert payload["CSP_SCRIPT_SRC"] == [
        "https://a.example.com",
        "https://b.example.com",
    ]
    assert (
        "ams.utils.middleware.content_security_policy.ContentSecurityPolicyMiddleware"
        in payload["MIDDLEWARE"]
    )
