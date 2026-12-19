FROM docker.io/node:26.15-bookworm-slim@sha256:7aca44a7e957ff8170d0ea1fcfdc4c5828cd31927abd829007d4e5b668ad207e

WORKDIR /app

# Change ownership of the working directory to the existing node user (uid 1000, gid 1000)
RUN chown -R node:node /app

# Switch to non-root user
USER node

COPY --chown=node:node ./package.json ./package-lock.json /app/

# The checksums let entrypoint.sh detect when node_modules is out of date.
RUN npm ci && npm cache clean --force \
  && sha256sum package.json package-lock.json > node_modules/.installed-checksums

# Chromium + its OS-level dependencies, for the docs screenshot suite (docs/screenshots/)
USER root
RUN npx playwright install-deps chromium
USER node
RUN npx playwright install chromium

COPY --chown=node:node ./compose/local/node/entrypoint.sh /entrypoint.sh

# Switch to root temporarily to chmod the entrypoint
USER root
RUN chmod +x /entrypoint.sh

# Allow conditional user setting (default to node, can override with --build-arg RUN_USER=root).
# Set last, so that builds for either user can share the cached layers above.
ARG RUN_USER=node
USER ${RUN_USER}

ENV PATH=./node_modules/.bin/:$PATH

ENTRYPOINT ["/entrypoint.sh"]
