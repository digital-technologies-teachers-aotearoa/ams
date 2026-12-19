# Dependencies

Every dependency is installed from a lockfile that records a hash for each package, so a build fails if a download doesn't match what was reviewed.
Images are pinned by digest, and pre-commit hooks by commit, for the same reason.

| Dependencies     | Declared in                                                     | Locked in              | Installed with                   |
| ---------------- | --------------------------------------------------------------- | ---------------------- | -------------------------------- |
| Python           | `pyproject.toml`                                                | `uv.lock`              | [uv](https://docs.astral.sh/uv/) |
| JavaScript       | `package.json`                                                  | `package-lock.json`    | `npm ci`                         |
| Images           | `FROM` lines in `compose/`, and both `docker-compose.yml` files | The digest after `@`   | Docker                           |
| Pre-commit hooks | `.pre-commit-config.yaml`                                       | The commit after `rev` | pre-commit                       |

Dependabot proposes updates to all of these, apart from the [build tool pins](#build-tool-pins).
Always commit a lockfile together with the file it locks, as builds fail if the two disagree.

## Python

Python packages are installed into `/opt/venv`, outside `/app`, because the repository is mounted over `/app` in development.

`pyproject.toml` splits them into groups:

| Group          | Used by                                                       |
| -------------- | ------------------------------------------------------------- |
| `dependencies` | Everywhere except the documentation image                     |
| `production`   | The production image, and development through the `dev` group |
| `dev`          | The development image only                                    |
| `docs`         | The documentation image only                                  |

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

## Runtime versions

Development, CI and production must use the same versions of Node, Python, Debian and PostgreSQL.
Each version is declared in several files, so CI runs a command that fails if they don't match.
When it fails, it lists every file that declares the version, which shows what still needs to change:

```bash
docker compose exec django python manage.py check_runtime_versions
```

It can't see the app specs of client sites, as they are in their own repositories.

### Node

Dependabot updates the `node` images in one pull request.
A new major version also needs `engines` changed in `package.json`, as `engine-strict` in `.npmrc` makes npm refuse to install with any other version.
Also change `node` in `.pre-commit-config.yaml`, which sets the version used to run Prettier.

### Python

Dependabot updates the `python` images to new patch releases, such as 3.13.19.

To move to a new version of Python:

1. Change `requires-python` in `pyproject.toml`, then run `check_runtime_versions` to find the other files to change.
2. Update the lockfile. The `django` container still has the old version of Python, so this lets uv download the new one:

   ```bash
   docker compose exec -e UV_PYTHON_DOWNLOADS=automatic django uv lock
   ```

3. Rebuild the images with `docker compose build django docs`.

### Debian

The `python` and `distroless` images in the production Dockerfile must use the same Debian release, as Python is compiled against one and runs on the other.

### PostgreSQL

The hosted databases decide which version to use, so upgrade those first.
Then raise the PostgreSQL limit in `.github/dependabot.yml`, and Dependabot will update both `docker-compose.yml` files in one pull request.
The version in `.do/app.yaml` needs to be changed by hand.

The local Discourse database uses its own image, `discourse/postgres`.
Only move it to a new major version once Discourse supports it.
The image upgrades an existing database when it starts, which needs internet access.

## Semgrep

Dependabot updates the Semgrep image in `compose/ci/semgrep/Dockerfile`.
Before merging an update, check whether Semgrep's default ignore list has changed, as `.semgrepignore` contains a copy of it.
