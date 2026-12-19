###################################################################################################
# Production Django Image (Multi-Stage Build)
# ---------------------------------------------------------------------------------
# Overview of stages:
# 1. client-builder      : Uses a Node image to install JS dependencies and build static assets.
# 2. uv                  : Provides the uv binary. Never part of the final image.
# 3. python (base alias) : Slim Python image (Trixie), shared by the two stages below.
# 4. python-build-stage  : Creates the Python virtual environment, then compiles translations and
#                          collects static files.
# 5. runtime-files       : Gathers Python and the few Debian packages needed at runtime.
# 6. python-run-stage    : Final runtime image: a distroless base plus the output of stages 4 and 5.
#
# Why this structure?
# - Smaller attack surface: the final image has no package manager, pip, Node, compilers or command
#   line tools. It contains only what the website needs to run, plus /bin/sh.
# - Better layer caching: dependencies are installed separately so most rebuilds reuse them unless
#   uv.lock changes.
# - Faster deployments: assets, translations and static files are built once, not at each start.
#
# The final image:
#   Based on https://github.com/GoogleContainerTools/distroless, which is Debian without a shell or
#   package manager. It runs as the unprivileged 'nonroot' user (65532). All files are owned by root,
#   so the application can't modify its own code, and it only writes to /tmp.
#   /bin/sh is added for start-web.sh, and so a host can run commands or open a console.
#
# Pinning strategy:
#   Base images are pinned by digest. Dependabot only updates images in FROM lines, so uv gets its
#   own stage rather than using `COPY --from=<image>`.
#   The Debian release of the python and distroless images must match (Trixie is Debian 13), as
#   Python and its packages are compiled against the system libraries of one and run on the other.
#   Python packages are installed from uv.lock and JS packages from package-lock.json. Both verify a
#   hash for every package, and the build fails if the lockfile is out of date.
#
# Entrypoint / Start scripts:
#   Provided via compose/production/django. ENTRYPOINT waits for the database, then runs the command.
#
# Environment variables:
#   PYTHONUNBUFFERED and PYTHONDONTWRITEBYTECODE are set for predictable logging and to avoid .pyc
#   creation. PATH puts the virtual environment first, so `python` and `gunicorn` resolve to it.
#
# Rebuild triggers (cache busting hints):
#   - Changes to package.json, package-lock.json or .npmrc => re-run npm ci + asset build.
#   - Changes to pyproject.toml or uv.lock => rebuild virtual environment layer.
#   - Changes to application code => rebuild assets, translations and static files.
#
###################################################################################################

# ---- Stage 1: Frontend asset build (Node) -------------------------------------------------------
FROM docker.io/node:26.15-bookworm-slim@sha256:7aca44a7e957ff8170d0ea1fcfdc4c5828cd31927abd829007d4e5b668ad207e AS client-builder

ARG APP_HOME=/app
WORKDIR ${APP_HOME}

# .npmrc makes npm refuse to install if Node doesn't match `engines` in package.json.
COPY ./package.json ./package-lock.json ./.npmrc ${APP_HOME}/
# Install JS dependencies; cache will be reused unless one of these files changes.
RUN npm ci && npm cache clean --force
COPY . ${APP_HOME}
# Produce production-grade static assets (e.g. minified JS/CSS)
RUN npm run build

# ---- uv (Python package installer), used by the build stage only --------------------------------
FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv

###################################################################################################
# Base Python image alias (shared between the build & runtime-files stages) -----------------------
# Using a single alias means Python packages are always built with the Python that runs them.
###################################################################################################
FROM docker.io/python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS python

###################################################################################################
# ---- Stage 2: Python build stage ---------------------------------------------------------------
# Installs compilation toolchain & headers needed to build dependencies without a wheel.
# Only the virtual environment and the application files are copied forward.
###################################################################################################
FROM python AS python-build-stage

ARG APP_HOME=/app

# Use the Python from the pinned base image; never download another one.
ENV UV_PYTHON_DOWNLOADS=never
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH=/opt/venv/bin:$PATH

COPY --from=uv /uv /usr/local/bin/uv

# Install system packages required solely for the build.
RUN apt-get update && apt-get install --no-install-recommends -y \
  # dependencies for building Python packages
  build-essential \
  # psycopg dependencies
  libpq-dev \
  # Translations dependencies
  gettext

# Copy only the dependency definitions, early, for layer caching.
WORKDIR /build
COPY ./pyproject.toml ./uv.lock ./

# Bytecode is compiled here as the runtime user can't write to the virtual environment.
RUN uv sync --locked --no-dev --group production --require-build-hashes --compile-bytecode

# Copy only what the website needs to run. In particular, not node_modules.
WORKDIR ${APP_HOME}
COPY --from=client-builder ${APP_HOME}/manage.py ./
COPY --from=client-builder ${APP_HOME}/config ./config
COPY --from=client-builder ${APP_HOME}/locale ./locale
COPY --from=client-builder ${APP_HOME}/ams ./ams

# Uses the production settings, as they decide which static files are collected and how they are
# named. Pages fail to load if the manifest that records those names is missing.
RUN --mount=type=bind,source=compose/production/django/build.env,target=/run/build.env \
  set -a && . /run/build.env && set +a \
  && python manage.py compilemessages \
  && python manage.py collectstatic --noinput \
  && test -f staticfiles/staticfiles.json


###################################################################################################
# ---- Stage 3: Runtime files ---------------------------------------------------------------------
# Gathers everything the final image needs from Debian and the Python image in /rootfs, as the final
# image has no package manager to install it with.
###################################################################################################
FROM python AS runtime-files

WORKDIR /debs

# If a package is missing, the checks in the final stage fail with "cannot open shared object file".
# See docs/docs/developer/dependencies.md.
#   libc6 to zlib1g      : already in the distroless base, but replaced with the latest version, so
#                          security fixes don't have to wait for an update to the base image
#   libpq5 to libsasl2-2 : psycopg (libpq5, then the libraries it needs)
#   libffi8              : Python's ctypes module
#   libgcc-s1, libstdc++6: Pillow, cryptography, nh3 and pydantic
#   dash                 : /bin/sh
# Trivy expects `apt-get update` to be followed by an install, but these are unpacked below instead.
# trivy:ignore:DS-0017
RUN apt-get update && apt-get download \
  libc6 \
  libssl3t64 \
  libzstd1 \
  zlib1g \
  libpq5 \
  libcom-err2 \
  libgssapi-krb5-2 \
  libk5crypto3 \
  libkeyutils1 \
  libkrb5-3 \
  libkrb5support0 \
  libldap2 \
  libsasl2-2 \
  libffi8 \
  libgcc-s1 \
  libstdc++6 \
  dash

# Unpack the packages, and record each one the way distroless does. Vulnerability scanners read
# these records, and would otherwise not know that the packages are there.
RUN mkdir -p /rootfs/var/lib/dpkg/status.d \
  && for deb in *.deb; do \
    dpkg-deb --extract "$deb" /rootfs \
    && dpkg-deb --field "$deb" > "/rootfs/var/lib/dpkg/status.d/$(dpkg-deb --field "$deb" Package)" \
    || exit 1; \
  done \
  && rm -r /rootfs/usr/share

# Copy Python without pip (or the copy of it in ensurepip), as nothing is installed at runtime and
# its vendored packages can have vulnerabilities of their own. The other modules need a display.
RUN mkdir -p /rootfs/usr/local/bin /rootfs/usr/local/lib \
  && cp -a /usr/local/bin/python3 /usr/local/bin/python3.13 /rootfs/usr/local/bin/ \
  && cp -a /usr/local/lib/libpython3* /usr/local/lib/python3.13 /rootfs/usr/local/lib/ \
  && rm -r /rootfs/usr/local/lib/python3.13/ensurepip \
    /rootfs/usr/local/lib/python3.13/idlelib \
    /rootfs/usr/local/lib/python3.13/tkinter \
    /rootfs/usr/local/lib/python3.13/turtledemo \
    /rootfs/usr/local/lib/python3.13/site-packages/*

# Copy and prepare the entrypoint and web start scripts. `sed` normalizes potential Windows line
# endings, and /start is a backward compatibility symlink for the old start script.
COPY ./compose/production/django/entrypoint.sh /rootfs/entrypoint
COPY ./compose/production/django/start-web.sh /rootfs/start-web.sh
RUN sed -i 's/\r$//g' /rootfs/entrypoint /rootfs/start-web.sh \
  && chmod +x /rootfs/entrypoint /rootfs/start-web.sh \
  && ln -s /start-web.sh /rootfs/start


###################################################################################################
# ---- Stage 4: Python runtime stage -------------------------------------------------------------
# Final image. Nothing can be installed here, so anything new has to come from an earlier stage.
###################################################################################################
FROM gcr.io/distroless/base-debian13:nonroot@sha256:90ec1ffea069bc956aefca8e868eaf22db7126950e25fc63913c07a5c518ec75 AS python-run-stage

ARG APP_HOME=/app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PATH=/opt/venv/bin:$PATH

COPY --from=runtime-files /rootfs/ /

# These stay owned by root, so the application can't modify its own code or dependencies. WORKDIR
# comes last, as it would otherwise create the directory with 'nonroot' as the owner.
COPY --from=python-build-stage /opt/venv /opt/venv
COPY --from=python-build-stage ${APP_HOME} ${APP_HOME}
WORKDIR ${APP_HOME}

USER 65532:65532

# Fail the build, rather than a deployment, if a library or Python module is missing: start Django
# with the production settings, then load every compiled extension.
RUN --mount=type=bind,source=compose/production/django/build.env,target=/run/build.env \
  set -a && . /run/build.env && set +a \
  && python manage.py check \
  && python -c "import ctypes, pathlib; [ctypes.CDLL(path) for path in pathlib.Path('/opt/venv').rglob('*.so')]"

ENTRYPOINT ["/entrypoint"]
