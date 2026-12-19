#!/bin/sh

# The production image has no bash or other command line tools, only /bin/sh and Python.
# Static files are collected when the image is built.

set -o errexit
set -o nounset

echo "[START-WEB] Starting gunicorn..."
exec gunicorn config.wsgi \
  --bind 0.0.0.0:5000 \
  --workers 2 \
  --threads 1 \
  --timeout 30 \
  --chdir=/app \
  --no-control-socket \
  --access-logfile - \
  --error-logfile - \
  --log-level info \
  --capture-output
