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

## Debian packages in the production image

The production image is based on [distroless](https://github.com/GoogleContainerTools/distroless), which has no package manager.
The few Debian packages it needs are listed in the `runtime-files` stage of `compose/production/django/Dockerfile`, and unpacked into the image.

The build checks that Django starts and that every compiled Python package loads.
If an update needs a library that isn't in the image, the build fails with an error like this:

```text
ImportError: libexample.so.1: cannot open shared object file: No such file or directory
```

Find the package that contains the file by searching for it on [packages.debian.org](https://packages.debian.org/) under "Search the contents of packages", with the distribution set to `trixie`.
Then add the package to the list.

The [end-to-end tests](contributing.md#end-to-end-tests) then check that the website works in the finished image.

Parts of Python's standard library that the website doesn't use are missing for the same reason, such as `sqlite3`, `lzma` and `bz2`.
If an update needs one, add the Debian package for the library it names.

The versions aren't pinned, because Debian removes old versions when it releases a security fix.
Each published image downloads the latest ones.
The exceptions are `ca-certificates` and `tzdata`, which come from the distroless image and update with it.

The `python` and `distroless` images must use the same Debian release.
Dependabot updates both within Debian 13 (Trixie), but moving to Debian 14 means changing both by hand in the same pull request.

## Images not updated by Dependabot

The Semgrep image in `.github/workflows/security.yml` needs to be updated by hand, as Dependabot doesn't update container images in workflows.
