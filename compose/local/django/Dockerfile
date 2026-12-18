# Dependabot only updates images in FROM lines, so uv gets its own stage.
FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv

# define an alias for the specific python version used in this file.
FROM docker.io/python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS python

# Python build stage
FROM python AS python-build-stage

# Use the Python from the pinned base image; never download another one.
ENV UV_PYTHON_DOWNLOADS=never
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

COPY --from=uv /uv /usr/local/bin/uv

# Install apt packages
RUN apt-get update && apt-get install --no-install-recommends -y \
  # dependencies for building Python packages
  build-essential \
  # psycopg dependencies
  libpq-dev

# Only the dependency definitions are copied here to ensure the install will be cached.
WORKDIR /build
COPY ./pyproject.toml ./uv.lock ./

# The `dev` group includes the `production` group.
RUN uv sync --locked --group dev --require-build-hashes --compile-bytecode


# Python 'run' stage
FROM python AS python-run-stage

ARG APP_HOME=/app
# Allow conditional user setting (default to dev-user, can override with --build-arg RUN_USER=root)
ARG RUN_USER=dev-user

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV UV_PYTHON_DOWNLOADS=never
# Outside of /app, as docker-compose.yml mounts the repository over it.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH=/opt/venv/bin:$PATH

WORKDIR ${APP_HOME}


# devcontainer dependencies and utils
RUN apt-get update && apt-get install --no-install-recommends -y \
  sudo git bash-completion nano ssh

# Create devcontainer user and add it to sudoers
RUN groupadd --gid 1000 dev-user \
  && useradd --uid 1000 --gid dev-user --shell /bin/bash --create-home dev-user \
  && echo dev-user ALL=\(root\) NOPASSWD:ALL > /etc/sudoers.d/dev-user \
  && chmod 0440 /etc/sudoers.d/dev-user


# Install required system dependencies
RUN apt-get update && apt-get install --no-install-recommends -y \
  # psycopg dependencies
  libpq5 \
  wait-for-it \
  # Translations dependencies
  gettext \
  # cleaning up unused files
  && apt-get purge -y --auto-remove -o APT::AutoRemove::RecommendsImportant=false \
  && rm -rf /var/lib/apt/lists/*

# All absolute dir copies ignore workdir instruction. All relative dir copies are wrt to the workdir instruction
# copy python virtual environment from python-build-stage, and uv to manage dependencies.
# dev-user owns the environment so that `uv add` and `uv sync` work in the container.
COPY --from=python-build-stage --chown=dev-user:dev-user /opt/venv /opt/venv
COPY --from=uv /uv /usr/local/bin/uv

# login shells reset PATH, so add the virtual environment again
RUN echo 'export PATH="/opt/venv/bin:$PATH"' > /etc/profile.d/venv.sh

COPY ./compose/production/django/entrypoint.sh /entrypoint
RUN sed -i 's/\r$//g' /entrypoint
RUN chmod +x /entrypoint

COPY ./compose/local/django/start /start
RUN sed -i 's/\r$//g' /start
RUN chmod +x /start



# copy application code to WORKDIR
COPY . ${APP_HOME}

USER ${RUN_USER}

ENTRYPOINT ["/entrypoint"]
