"""Tests for the check_runtime_versions management command."""

from io import StringIO

import pytest
from django.core import management
from django.core.management.base import CommandError
from django.test import override_settings

from ams.utils.management.commands.check_runtime_versions import LOCAL_DJANGO
from ams.utils.management.commands.check_runtime_versions import LOCAL_DOCS
from ams.utils.management.commands.check_runtime_versions import LOCAL_NODE
from ams.utils.management.commands.check_runtime_versions import PRODUCTION

PYTHON_IMAGE = "FROM docker.io/python:3.13.1-slim-trixie@sha256:aaa"
NODE_IMAGE = "FROM docker.io/node:26.1-bookworm-slim@sha256:bbb"
POSTGRES_IMAGE = "image: docker.io/postgres:18.1@sha256:ddd"

FILES = {
    "package.json": '{\n  "engines": {\n    "node": "26"\n  }\n}\n',
    ".python-version": "3.13\n",
    ".pre-commit-config.yaml": (
        "default_language_version:\n  python: python3.13\n  node: 26.1.0\n\nrepos: []\n"
    ),
    "pyproject.toml": (
        '[project]\nrequires-python = "==3.13.*"\n\n'
        '[tool.mypy]\npython_version = "3.13"\n\n'
        '[tool.ruff]\ntarget-version = "py313"\n'
    ),
    LOCAL_DJANGO: f"{PYTHON_IMAGE} AS python\nFROM python AS x\n",
    LOCAL_DOCS: f"{PYTHON_IMAGE}\n",
    LOCAL_NODE: f"{NODE_IMAGE}\n",
    PRODUCTION: (
        f"{NODE_IMAGE} AS client-builder\n"
        f"{PYTHON_IMAGE} AS python\n"
        "RUN cp -a /usr/local/bin/python3 /usr/local/lib/python3.13 /rootfs/\n"
        "FROM gcr.io/distroless/base-debian13:nonroot@sha256:ccc AS python-run-stage\n"
    ),
    "docker-compose.yml": (
        "services:\n"
        f"  postgres:\n    {POSTGRES_IMAGE}\n"
        "  discourse_postgres:\n    image: discourse/postgres:pg15\n"
    ),
    "e2e/docker-compose.yml": f"services:\n  postgres:\n    {POSTGRES_IMAGE}\n",
    ".do/app.yaml": (
        "databases:\n  - engine: PG\n    name: db\n    version: '18'\n"
        "domains:\n  - domain: example.com\n"
    ),
}


@pytest.fixture
def project(tmp_path):
    """A project where every declared version matches."""
    for path, source in FILES.items():
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source)
    with override_settings(BASE_DIR=tmp_path):
        yield tmp_path


@pytest.mark.usefixtures("project")
def test_command_passes_when_versions_match():
    management.call_command("check_runtime_versions")


@pytest.mark.parametrize(
    ("path", "old", "new", "expected"),
    [
        pytest.param("package.json", "26", "24", ":3 - 24", id="node-engines"),
        pytest.param(
            LOCAL_NODE,
            "node:26",
            "node:28",
            ":1 - 28",
            id="node-local-major",
        ),
        pytest.param(LOCAL_NODE, "26.1", "26.2", ":1 - 26.2-", id="node-local-minor"),
        pytest.param(LOCAL_NODE, "bbb", "bbc", "@sha256:bbc", id="node-local-digest"),
        pytest.param(PRODUCTION, "node:26", "node:28", ":1 - 28", id="node-prod-major"),
        pytest.param(PRODUCTION, "bbb", "bbc", "@sha256:bbc", id="node-prod-digest"),
        pytest.param(
            ".python-version",
            "3.13",
            "3.14",
            ":1 - 3.14",
            id="python-version",
        ),
        pytest.param(
            ".pre-commit-config.yaml",
            "26.1",
            "27.1",
            ":3 - 27",
            id="node-pre-commit",
        ),
        pytest.param(
            ".pre-commit-config.yaml",
            "3.13",
            "3.14",
            ":2 - 3.14",
            id="python-pre-commit",
        ),
        pytest.param(
            "pyproject.toml",
            "==3.13",
            "==3.14",
            ":2 - 3.14",
            id="python-requires",
        ),
        pytest.param(
            "pyproject.toml",
            '"3.13"',
            '"3.14"',
            ":5 - 3.14",
            id="python-mypy",
        ),
        pytest.param("pyproject.toml", "py313", "py312", ":8 - 3.12", id="python-ruff"),
        pytest.param(LOCAL_DJANGO, "3.13.1", "3.14.0", ":1 - 3.14", id="python-django"),
        pytest.param(
            LOCAL_DJANGO,
            "3.13.1",
            "3.13.2",
            ":1 - 3.13.2-",
            id="python-django-patch",
        ),
        pytest.param(LOCAL_DOCS, "3.13.1", "3.14.0", ":1 - 3.14", id="python-docs"),
        pytest.param(LOCAL_DOCS, "aaa", "aab", "@sha256:aab", id="python-docs-digest"),
        pytest.param(PRODUCTION, "3.13.1", "3.14.0", ":2 - 3.14", id="python-prod"),
        pytest.param(
            PRODUCTION,
            "/python3.13",
            "/python3.14",
            ":3 - 3.14",
            id="python-prod-path",
        ),
        pytest.param(PRODUCTION, "trixie", "forky", ":2 - 14", id="debian-python"),
        pytest.param(
            PRODUCTION,
            "debian13",
            "debian14",
            ":4 - 14",
            id="debian-distroless",
        ),
        pytest.param(
            "docker-compose.yml",
            "postgres:18",
            "postgres:19",
            ":3 - 19",
            id="postgres-local",
        ),
        pytest.param(
            "e2e/docker-compose.yml",
            "postgres:18",
            "postgres:19",
            ":3 - 19",
            id="postgres-e2e",
        ),
        pytest.param(
            "docker-compose.yml",
            "18.1",
            "18.2",
            ":3 - 18.2@",
            id="postgres-local-minor",
        ),
        pytest.param(
            "e2e/docker-compose.yml",
            "ddd",
            "dde",
            "@sha256:dde",
            id="postgres-e2e-digest",
        ),
        pytest.param(".do/app.yaml", "18", "16", ":4 - 16", id="postgres-app-spec"),
    ],
)
def test_command_fails_when_one_version_changes(project, path, old, new, expected):
    stdout = StringIO()
    file = project / path
    assert file.read_text().count(old) == 1
    file.write_text(file.read_text().replace(old, new))

    with pytest.raises(CommandError):
        management.call_command("check_runtime_versions", stdout=stdout)

    lines = stdout.getvalue().splitlines()
    assert any(path in line and expected in line for line in lines)


def test_command_fails_when_all_declarations_are_missing(project, capsys):
    """Nothing to compare must not count as everything matching."""
    for path in ("docker-compose.yml", "e2e/docker-compose.yml", ".do/app.yaml"):
        (project / path).write_text("services: {}\n")

    with pytest.raises(CommandError):
        management.call_command("check_runtime_versions")

    assert ".do/app.yaml - not found" in capsys.readouterr().out


def test_command_passes_against_current_repo_state():
    management.call_command("check_runtime_versions")
