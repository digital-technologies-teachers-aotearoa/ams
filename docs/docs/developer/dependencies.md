# Dependencies

Every dependency is installed from a lockfile that records a hash for each package, so a build fails if a download doesn't match what was reviewed.
Base images are pinned by digest for the same reason.

| Dependencies | Declared in | Locked in | Installed with |
| --- | --- | --- | --- |
| Python | `pyproject.toml` | `uv.lock` | [uv](https://docs.astral.sh/uv/) |
| JavaScript | `package.json` | `package-lock.json` | `npm ci` |
| Base images | `FROM` lines in `compose/` | The digest after `@` | Docker |

Dependabot proposes updates to all of these.
Always commit a lockfile together with the file it locks, as builds fail if the two disagree.

## Python

Python packages are installed into `/opt/venv`, outside `/app`, because the repository is mounted over `/app` in development.

`pyproject.toml` splits them into groups:

| Group | Used by |
| --- | --- |
| `dependencies` | Everywhere except the documentation image |
| `production` | The production image, and development through the `dev` group |
| `dev` | The development image only |
| `docs` | The documentation image only |

Run uv inside the `django` container, so that everyone uses the same version of it:

```bash
# Add a package
docker compose exec django uv add "package==1.2.3"

# Add a package to a group
docker compose exec django uv add --group dev "package==1.2.3"

# Update a package that is only installed because another package needs it
docker compose exec django uv lock --upgrade-package package

# Install what is in uv.lock, for example after switching branches
docker compose exec django uv sync --locked
```

These change the running container only.
Rebuild the image with `docker compose build django` to keep the change when the container is recreated.

### Build tool pins

`psycopg-c` and `xero-python` are only published as source, so they are built while the image is built.
The tools that build them are pinned by hash in `build-constraint-dependencies` in `pyproject.toml`.

Dependabot doesn't update these pins.
`psycopg-c` requires an exact version of `setuptools`, so an update to `psycopg` can fail to build until the pin is changed to match:

1. Find the version the build error asks for.
2. Copy the SHA256 hash of its `.whl` file from the "Download files" page on [PyPI](https://pypi.org/project/setuptools/#files).
3. Update the version and hash in `pyproject.toml`, then run `docker compose exec django uv lock`.

## JavaScript

```bash
# Add a package
docker compose exec node npm install --save-exact package@1.2.3
```

When the `node` container starts, it runs `npm ci` if `package.json` or `package-lock.json` have changed since the last install.
If the two files disagree, the container stops.
Update the lockfile with:

```bash
docker compose run --rm --entrypoint npm node install
```

## Images not updated by Dependabot

The Semgrep image in `.github/workflows/security.yml` needs to be updated by hand, as Dependabot doesn't update container images in workflows.
