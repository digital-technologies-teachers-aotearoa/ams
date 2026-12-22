# Contributing

Everyone taking part in AMS must follow the [code of conduct](https://github.com/digital-technologies-teachers-aotearoa/ams/blob/main/CODE_OF_CONDUCT.md).
How the project is run, and who decides what, is described in the [governance document](https://github.com/digital-technologies-teachers-aotearoa/ams/blob/main/GOVERNANCE.md).

The repository has been setup for use with Dev Containers with Visual Studio Code.
It is possible to develop the project locally, but we recommend using Dev Containers for a simplified and consistent development experience.

## Using Dev Containers

### Requirements

- Docker & Docker Compose
    - The Docker Desktop application includes both of these.

### Setup

After cloning the repository to your machine:

1. Start the Docker containers using Docker Compose: `docker compose up -d`.
    - The first time this runs, it may take some time to build the required images.
    - A [justfile](https://github.com/casey/just) is provided to shortcut commands, use `just up`.
2. Open the repository in Visual Studio Code and a prompt will appear stating a Dev Container configuration is available. Click 'Reopen in Container'.
    - If this prompt does not appear, you can also trigger the command from the Command Palette: 'Dev Containers: Reopen in Container'.

Visual Studio should then reopen within the `django` container.
All required dependencies for Python will be already installed.

### Usage

To run the Django web server, run `python manage.py runserver 0.0.0.0:8000` or use the preset alias `runserver`.
Creating an additional terminal window can be useful for running other commands such as `makemigrations` or `migrate`.

The following URLs should then be available:

- [Django website - `localhost:3000`](http://localhost:3000) (includes BrowserSync for hot reloading)
- [BrowserSync UI - `localhost:3001`](http://localhost:3001)
- [Documentation - `localhost:8001`](http://localhost:8001)
- [Local email server - `localhost:8025`](http://localhost:8025)

Additionally, the database will be available on `localhost:5432`.

## Local development guide

### Common commands

- Start the server:

    ```bash
    python manage.py runserver 0.0.0.0:8000
    ```

    - If you are using Dev Containers, an alias is preset for you:

        ```bash
        runserver
        ```

- Load sample data for development:

    ```bash
    python manage.py sample_data
    ```

- Run tests and coverage:

    ```bash
    pytest
    coverage run -m pytest && coverage html
    ```

- Run JavaScript tests:

    ```bash
    docker-compose exec node npm test
    ```

    - Watch mode (auto-rerun on changes):

        ```bash
        docker-compose exec node npm run test:watch
        ```

    - Generate coverage report:

        ```bash
        docker-compose exec node npm run test:coverage
        ```

    Coverage reports are generated in `coverage/` directory.

- Type checks:

    ```bash
    mypy ams
    ```

### End-to-end tests

The Django tests run in the development image, so a small set of browser tests checks the production image.
They run the deployment steps on an empty database and start the website with the production settings.
Then they log in, publish a page in the CMS, and open the Django admin.
A test also fails if a page has a JavaScript error, if something it needs doesn't load, or if the Content Security Policy blocks something.

CI runs the tests on pull requests into the main branch, and again before publishing an image from it.
An image is only published if they pass.
To run them yourself:

```bash
docker build --file compose/production/django/Dockerfile --tag ams-django .
docker compose --file e2e/docker-compose.yml run --build tests
```

If they fail, look at the logs of the website and of the deployment steps:

```bash
docker compose --file e2e/docker-compose.yml logs website deploy
```

Each failed test also has a trace, which shows the page and its network requests at every step.
Copy the traces to `test-results/`, then open a `trace.zip` file at [trace.playwright.dev](https://trace.playwright.dev/).
For a failure in CI, download `e2e-traces` from the workflow run instead.

```bash
docker compose --file e2e/docker-compose.yml cp --all tests:/tmp/test-results .
```

Afterwards, remove the containers and database:

```bash
docker compose --file e2e/docker-compose.yml down --volumes --remove-orphans
```

Emails, uploaded files and billing aren't covered, as the production settings only support real services for them.

When adding a test, follow Playwright's [best practices](https://playwright.dev/docs/best-practices):

- Put it in the file in `e2e/tests/` for that part of the website, and move steps that several tests need to `e2e/helpers.js`.
- Import `test` and `expect` from `e2e/fixtures.js`, which adds the checks for errors and blocks other websites.
- Find elements the way a user would, such as `getByRole` or `getByLabel`, rather than by CSS selector or ID.
- Don't rely on other tests, as they run in parallel and share a database.

### Justfile shortcuts

The repository includes a `justfile` with common tasks.
This is useful for starting or stopping the containers from the host machine.

### Database & migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### Environment settings

- Environment values are loaded from `.envs/.local/` files.
- Django settings files live in `config/settings/` (`local.py`, `production.py`, `test.py`).

#### Optional private settings

For optional features like billing integrations, you can create a `django-private.ini` file in `.envs/.local/`:

1. Copy the example file:

    ```bash
    cp .envs/.local/django-private-example.ini .envs/.local/django-private.ini
    ```

2. Update the values in `django-private.ini` with your actual credentials.

The `django-private.ini` file supports the following optional settings:

- **Feature Flags:**
    - `AMS_EVENTS_ENABLED` - Enable the events module (default: `False`). See [Feature Flags](feature-flags.md) for details.

- **Billing Service Configuration:**
    - `AMS_BILLING_SERVICE_CLASS` - The billing service provider class (e.g., `"ams.billing.providers.xero.XeroBillingService"`)

- **Xero Integration** (if using Xero as billing provider):
    - `XERO_CLIENT_ID` - Your Xero OAuth2 client ID
    - `XERO_CLIENT_SECRET` - Your Xero OAuth2 client secret
    - `XERO_TENANT_ID` - Your Xero tenant/organisation ID
    - `XERO_WEBHOOK_KEY` - Webhook signing key for Xero webhooks
    - `XERO_ACCOUNT_CODE` - Default account code for invoices (e.g., `"200"`)
    - `XERO_AMOUNT_TYPE` - Tax amount type: `"INCLUSIVE"` or `"EXCLUSIVE"`
    - `XERO_CURRENCY_CODE` - Currency code for invoices (e.g., `"NZD"`)

- **Local Development:**
    - `NGROK_HOST` - Your ngrok tunnel URL for webhook testing (e.g., `"your-subdomain.ngrok-free.dev"`)

**Note:** The `django-private.ini` file is gitignored and should never be committed to version control as it contains sensitive credentials.

### Coding conventions

- Keep changes focused; update docs for new features.
- Write tests for new functionality and ensure coverage.
- When fixing a bug, add a regression test that fails without the fix.
    If a test isn't practical, explain why in the pull request.
- Follow Django app structure (`models.py`, `views.py`, `urls.py`, `tests/`).

### Coding standards

Contributions must follow these style guides:

| Language | Style guide | Checked by |
| -------- | ----------- | ---------- |
| Python | [PEP 8](https://peps.python.org/pep-0008/) and [Django's coding style](https://docs.djangoproject.com/en/stable/internals/contributing/writing-code/coding-style/), as set up in `pyproject.toml` | [Ruff](https://docs.astral.sh/ruff/) |
| Django templates | [djLint's rules](https://www.djlint.com/docs/linter/), as set up in `pyproject.toml` | [djLint](https://www.djlint.com/) |
| JavaScript, SCSS and YAML | [Prettier's code style](https://prettier.io/docs/options), as set up in `.pre-commit-config.yaml` | [Prettier](https://prettier.io/) |
| Documentation | [Documentation conventions](docs-conventions.md) | Review |

[pre-commit](https://pre-commit.com/) runs these tools, and CI must pass before a pull request can be merged.
To run them before each commit, run `pre-commit install` once.

### Signing off your commits

AMS uses the [Developer Certificate of Origin (DCO)](https://developercertificate.org/).
By signing off a commit, you confirm that you wrote the change, or otherwise have the right to submit it under the project's [MIT License](https://github.com/digital-technologies-teachers-aotearoa/ams/blob/main/LICENSE).

Sign off each commit with the `-s` flag:

```bash
git commit -s -m "fix: Describe your change"
```

This adds a `Signed-off-by` line with your name and email to the commit message.
To sign off commits you've already made on your branch, run `git rebase --signoff main`.
