"""Module for the custom Django check_runtime_versions command."""

import re
from pathlib import Path

from django.conf import settings
from django.core import management

from ams.utils.management.commands._constants import LOG_HEADER

NOT_FOUND = "not found"

LOCAL_DJANGO = "compose/local/django/Dockerfile"
LOCAL_DOCS = "compose/local/docs/Dockerfile"
LOCAL_NODE = "compose/local/node/Dockerfile"
PRODUCTION = "compose/production/django/Dockerfile"

# Python images name their Debian release, but distroless images number it.
# Add a release here before moving to it.
DEBIAN_RELEASES = {"trixie": "13", "forky": "14"}

# Every place that declares a version, as a file and a pattern that captures it.
# Everything listed under the same name must match.
DECLARATIONS = {
    "Node": [
        ("package.json", r'"engines": \{\s*"node": "(\d+)"'),
        (".pre-commit-config.yaml", r"^  node: (\d+)\."),
        (LOCAL_NODE, r"^FROM docker\.io/node:(\d+)"),
        (PRODUCTION, r"^FROM docker\.io/node:(\d+)"),
    ],
    "Node image": [
        (LOCAL_NODE, r"^FROM docker\.io/node:(\S+)"),
        (PRODUCTION, r"^FROM docker\.io/node:(\S+)"),
    ],
    "Python": [
        (".python-version", r"^(\d+\.\d+)"),
        (".pre-commit-config.yaml", r"^  python: python(\d+\.\d+)$"),
        ("pyproject.toml", r'^requires-python = "==(\d+\.\d+)\.\*"$'),
        # mypy
        ("pyproject.toml", r'^python_version = "(\d+\.\d+)"$'),
        # Ruff, which writes 3.13 as py313
        ("pyproject.toml", r'^target-version = "py(\d)(\d+)"$'),
        (LOCAL_DJANGO, r"^FROM docker\.io/python:(\d+\.\d+)"),
        (LOCAL_DOCS, r"^FROM docker\.io/python:(\d+\.\d+)"),
        (PRODUCTION, r"^FROM docker\.io/python:(\d+\.\d+)"),
        # Paths such as /usr/local/lib/python3.13
        (PRODUCTION, r"/python(\d+\.\d+)"),
    ],
    "Python image": [
        (LOCAL_DJANGO, r"^FROM docker\.io/python:(\S+)"),
        (LOCAL_DOCS, r"^FROM docker\.io/python:(\S+)"),
        (PRODUCTION, r"^FROM docker\.io/python:(\S+)"),
    ],
    # Python is compiled against the Debian release of one image and runs on the other.
    # The Node images aren't included, as they only build the front-end assets.
    "Debian": [
        (PRODUCTION, r"^FROM docker\.io/python:[\d.]+-slim-([a-z]+)"),
        (PRODUCTION, r"^FROM gcr\.io/distroless/base-debian(\d+)"),
    ],
    "PostgreSQL": [
        ("docker-compose.yml", r"^ +image: docker\.io/postgres:(\d+)"),
        ("e2e/docker-compose.yml", r"^ +image: docker\.io/postgres:(\d+)"),
        (".do/app.yaml", r"^  - engine: PG\n(?:    .*\n)*?    version: '(\d+)'"),
    ],
    "PostgreSQL image": [
        ("docker-compose.yml", r"^ +image: docker\.io/postgres:(\S+)"),
        ("e2e/docker-compose.yml", r"^ +image: docker\.io/postgres:(\S+)"),
    ],
}


def find_versions(path: str, pattern: str) -> dict[str, str]:
    """Find each version a pattern captures in a file, and where it first appears."""
    source = (Path(settings.BASE_DIR) / path).read_text()
    versions: dict[str, str] = {}
    for match in re.finditer(pattern, source, re.MULTILINE):
        version = ".".join(match.groups())
        line = source.count("\n", 0, match.start(1)) + 1
        versions.setdefault(DEBIAN_RELEASES.get(version, version), f"{path}:{line}")
    # A pattern that no longer matches must fail the check, not be skipped.
    return versions or {NOT_FOUND: path}


class Command(management.base.BaseCommand):
    """Required command class for the custom Django check_runtime_versions command."""

    help = (
        "Verify that every file declaring a version of Node, Python, Debian or "
        "PostgreSQL declares the same one, so development, CI and production "
        "cannot silently drift apart."
    )

    def handle(self, *args, **options):
        """Automatically called when the check_runtime_versions command is given."""
        self.stdout.write(LOG_HEADER.format("📋 Check runtime versions"))

        has_mismatch = False
        for name, declarations in DECLARATIONS.items():
            found = [
                (version, location)
                for path, pattern in declarations
                for version, location in find_versions(path, pattern).items()
            ]
            versions = {version for version, _ in found}
            if len(versions) == 1 and NOT_FOUND not in versions:
                self.stdout.write(f"✅ {name}: {versions.pop()}")
                continue
            has_mismatch = True
            self.stdout.write(f"❌ {name} versions don't match:")
            for version, location in found:
                self.stdout.write(f"   {location} - {version}")

        if has_mismatch:
            msg = (
                "Runtime versions don't match. See 'Runtime versions' in "
                "docs/docs/developer/dependencies.md."
            )
            raise management.base.CommandError(msg)
