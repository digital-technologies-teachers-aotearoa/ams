###################################################################################################
# Production Django Image (Multi-Stage Build)
# ---------------------------------------------------------------------------------
# Overview of stages:
# 1. client-builder      : Uses a Node image to install JS dependencies and build static assets.
# 2. uv                  : Provides the uv binary. Never part of the final image.
# 3. python (base alias) : Shared slim Python base image (Trixie) to avoid repetition.
# 4. python-build-stage  : Installs build tooling and creates the Python virtual environment.
# 5. python-run-stage    : Final runtime image: copies the virtual environment, adds system/runtime
#                          deps, copies application code and built assets, sets up a non-root user,
#                          and defines the container entrypoint.
#
# Why this structure?
# - Smaller final image: build dependencies (gcc, headers) stay only in the build stage.
# - Better layer caching: dependencies are installed separately so most rebuilds reuse them unless
#   uv.lock changes.
# - Faster deployments: compiling assets & dependencies happens once per change set.
# - Security: final image runs as an unprivileged 'django' user and excludes the build toolchain,
#   uv and pip.
#
# Pinning strategy:
#   Base images are pinned by digest. Dependabot only updates images in FROM lines, so uv gets its
#   own stage rather than using `COPY --from=<image>`.
#   Python packages are installed from uv.lock and JS packages from package-lock.json. Both verify a
#   hash for every package, and the build fails if the lockfile is out of date.
#
# Static assets:
#   Node builds front-end assets (e.g. via npm run build) in the client-builder stage; the built
#   output is copied into the final Python image alongside the Django code base.
#
# Internationalization:
#   `compilemessages` is invoked after dependencies are installed and the user context is set, to
#   ensure translation .mo files are present in the runtime image.
#
# Entrypoint / Start scripts:
#   Provided via compose/production/django. They are copied in, line endings normalized, and marked
#   executable. ENTRYPOINT launches the primary orchestration script.
#
# Environment variables:
#   PYTHONUNBUFFERED and PYTHONDONTWRITEBYTECODE are set for predictable logging and to avoid .pyc
#   creation. PATH puts the virtual environment first, so `python` and `gunicorn` resolve to it.
#
# Rebuild triggers (cache busting hints):
#   - Changes to package.json or package-lock.json => re-run npm ci + asset build.
#   - Changes to pyproject.toml or uv.lock => rebuild virtual environment layer.
#   - Changes to application code => only final copy layer invalidated.
#
###################################################################################################

# ---- Stage 1: Frontend asset build (Node) -------------------------------------------------------
FROM docker.io/node:24.6-bookworm-slim@sha256:9b741b28148b0195d62fa456ed84dd6c953c1f17a3761f3e6e6797a754d9edff AS client-builder

ARG APP_HOME=/app
WORKDIR ${APP_HOME}

COPY ./package.json ./package-lock.json ${APP_HOME}/
# Install JS dependencies; cache will be reused unless package.json or the lockfile changes.
RUN npm ci && npm cache clean --force
COPY . ${APP_HOME}
# Produce production-grade static assets (e.g. minified JS/CSS)
RUN npm run build

# ---- uv (Python package installer), used by the build stage only --------------------------------
FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv

###################################################################################################
# Base Python image alias (shared between build & run stages) -------------------------------------
# Using a single alias lets us pin the version once and reuse it for consistency.
###################################################################################################
FROM docker.io/python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS python

###################################################################################################
# ---- Stage 2: Python build stage ---------------------------------------------------------------
# Installs compilation toolchain & headers needed to build dependencies without a wheel.
# All heavy build artifacts remain in this stage; only the virtual environment is copied forward.
###################################################################################################
FROM python AS python-build-stage

# Use the Python from the pinned base image; never download another one.
ENV UV_PYTHON_DOWNLOADS=never
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

COPY --from=uv /uv /usr/local/bin/uv

# Install system packages required solely for building Python dependencies.
RUN apt-get update && apt-get install --no-install-recommends -y \
  # dependencies for building Python packages
  build-essential \
  # psycopg dependencies
  libpq-dev

# Copy only the dependency definitions, early, for layer caching.
WORKDIR /build
COPY ./pyproject.toml ./uv.lock ./

# Bytecode is compiled here as the runtime user can't write to the virtual environment.
RUN uv sync --locked --no-dev --group production --require-build-hashes --compile-bytecode


###################################################################################################
# ---- Stage 3: Python runtime stage -------------------------------------------------------------
# Lightweight final image: installs only runtime system packages, the virtual environment,
# application code and built static assets. Creates non-root user 'django'.
###################################################################################################
FROM python AS python-run-stage

ARG APP_HOME=/app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PATH=/opt/venv/bin:$PATH

WORKDIR ${APP_HOME}

# Create an unprivileged system user & group for running the application.
RUN addgroup --system django \
  && adduser --system --ingroup django django


# Install runtime system dependencies only (no build-essential here for smaller, safer image)
# `upgrade` picks up Debian security fixes released since the base image was built.
RUN apt-get update && apt-get upgrade -y && apt-get install --no-install-recommends -y \
  # psycopg dependencies
  libpq5 \
  # Translations dependencies
  gettext \
  # entrypoint
  wait-for-it \
  # cleaning up unused files
  && apt-get purge -y --auto-remove -o APT::AutoRemove::RecommendsImportant=false \
  && rm -rf /var/lib/apt/lists/*

# Remove pip (and the copy bundled for ensurepip), as nothing is installed at runtime and its
# vendored packages can have vulnerabilities of their own.
RUN pip uninstall --yes --root-user-action=ignore pip \
  && rm -r /usr/local/lib/python3.*/ensurepip

# Copy the virtual environment from the build stage. It stays owned by root, so the application
# can't modify its own dependencies.
COPY --from=python-build-stage /opt/venv /opt/venv


# Copy and prepare entrypoint script.
COPY --chown=django:django ./compose/production/django/entrypoint.sh /entrypoint
RUN sed -i 's/\r$//g' /entrypoint  # Normalize potential Windows line endings.
RUN chmod +x /entrypoint


# Copy and prepare web start script.
COPY --chown=django:django ./compose/production/django/start-web.sh /start-web.sh
RUN sed -i 's/\r$//g' /start-web.sh  # Normalize potential Windows line endings.
RUN chmod +x /start-web.sh

# Create backward compatibility symlink for old start script.
RUN ln -s /start-web.sh /start

# Copy application source code AND previously built static assets from client-builder stage.
COPY --from=client-builder --chown=django:django ${APP_HOME} ${APP_HOME}

# Ensure 'django' user owns the entire application directory tree.
RUN chown -R django:django ${APP_HOME}

USER django

# Compile translation message files with required settings blanked.
RUN DJANGO_SETTINGS_MODULE="config.settings.test" \
  ENVIRONMENT="build" \
  POSTGRES_DB="" \
  POSTGRES_USER="" \
  POSTGRES_PASSWORD="" \
  POSTGRES_HOST="" \
  DJANGO_MEDIA_PUBLIC_BUCKET_NAME="" \
  DJANGO_MEDIA_PUBLIC_ENDPOINT_URL="" \
  DJANGO_MEDIA_PUBLIC_ACCESS_KEY="" \
  DJANGO_MEDIA_PUBLIC_SECRET_KEY="" \
  DJANGO_MEDIA_PRIVATE_BUCKET_NAME="" \
  DJANGO_MEDIA_PRIVATE_ENDPOINT_URL="" \
  DJANGO_MEDIA_PRIVATE_ACCESS_KEY="" \
  DJANGO_MEDIA_PRIVATE_SECRET_KEY="" \
  python manage.py compilemessages

ENTRYPOINT ["/entrypoint"]
