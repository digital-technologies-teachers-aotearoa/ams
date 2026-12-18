#!/bin/bash
set -e

# Reinstall if package.json or package-lock.json differ from what node_modules was installed from
if ! sha256sum --check --status node_modules/.installed-checksums 2>/dev/null; then
    echo "📦 Installing npm dependencies from package-lock.json..."
    if ! npm ci; then
        echo "✗ If package.json and package-lock.json are out of sync, update the lockfile with:" >&2
        echo "  docker compose run --rm --entrypoint npm node install" >&2
        exit 1
    fi
    sha256sum package.json package-lock.json > node_modules/.installed-checksums
else
    echo "✓ Dependencies are up to date"
fi

# Execute the command passed to the entrypoint
exec "$@"
