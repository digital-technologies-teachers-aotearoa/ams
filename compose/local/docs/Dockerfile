# Dependabot only updates images in FROM lines, so uv gets its own stage.
FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv

FROM docker.io/python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PYTHONUNBUFFERED=1
# Use the Python from the pinned base image; never download another one.
ENV UV_PYTHON_DOWNLOADS=never
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV PATH=/opt/venv/bin:$PATH

COPY --from=uv /uv /usr/local/bin/uv

WORKDIR /build
COPY ./pyproject.toml ./uv.lock ./
RUN uv sync --locked --only-group docs --no-build --no-cache --compile-bytecode

WORKDIR /docs

USER 1000:1000

EXPOSE 8000

ENTRYPOINT ["mkdocs"]
CMD ["serve", "--dev-addr=0.0.0.0:8000"]
