# Deployment

**Who this page is for:** the provider — the person or team deploying and maintaining an AMS instance.

Upon a push to the `main` branch, a Docker image is built and stored on [GitHub Container Registry](https://github.com/digital-technologies-teachers-aotearoa/ams/pkgs/container/ams-django).
By running this image, AMS can be deployed on any platform that supports Docker containers — for example [DigitalOcean](https://www.digitalocean.com/) App Platform, or a self-managed system such as [Kubernetes](https://kubernetes.io/).
This page describes what any deployment needs, independent of platform.

For a worked example of applying this to one concrete stack, see [Worked example: DigitalOcean + Postmark + Cloudflare](provisioning-runbook.md) — it follows the requirements below using DigitalOcean App Platform, Postmark, and Cloudflare, adding the platform-specific steps (App Platform sizing, Spaces buckets, DNS) on top of what's documented here.
For the AMS project's own development site (currently offline, and never used for client instances), see [AMS project development site](../developer/project-dev-site.md).

## Container architecture

AMS runs as a single container, running gunicorn only to serve HTTP requests — see `compose/production/django/start-web.sh` for the exact startup command.
There is no separate background worker process or task queue: scheduled/background work (currently just syncing Xero invoice updates) runs as a one-off invocation of a management command on whatever schedule your platform provides (e.g. a cron job or a scheduled-job feature), not a long-running worker.
See [Deployment steps](#deployment-steps) below for the management commands involved.

### What the image contains

The image is based on [distroless](https://github.com/GoogleContainerTools/distroless) Debian, and contains only what the website needs to run.
This leaves an attacker less to work with, but it also affects how you run and debug the container:

- The only command line tools are `/bin/sh` and Python.
  There is no `bash`, `ls`, `curl` or package manager, so install nothing at runtime and use `python manage.py` for maintenance tasks.
- It runs as an unprivileged user (ID `65532`) that can't change the application's files.
- The application only writes to `/tmp`, so the container can run with a read-only filesystem if `/tmp` is writable.
- Static files are collected when the image is built, so there is no need to run `collectstatic`.

## Requirements

- PostgreSQL database.
- Media storage (storage buckets):
    - Requires Amazon S3, DigitalOcean Spaces, or [any other S3-compatible provider](https://django-storages.readthedocs.io/en/latest/backends/s3_compatible/index.html).
    - Additional details regarding media related environment variables can be found on [this settings page](https://django-storages.readthedocs.io/en/latest/backends/amazon-S3.html#settings), matching settings by suffix (for example: `AWS_S3_ENDPOINT_URL` and `DJANGO_MEDIA_PUBLIC_ENDPOINT_URL` are equivalent).
    - Files uploaded have ACLs applied to them, so buckets currently don't require policies applied to them.
- Observability: an error-tracking sink and a log-ingestion sink — both required today (see [Hard requirements](#hard-requirements-today) below); currently configured for [Better Stack](https://betterstack.com/), which covers both.

## Container resources

**Memory requirements:**

Memory requirements depend on your deployment configuration:

- **Minimum:** 512MB RAM, suitable for low-traffic sites or development environments (limited request throughput).
- **Recommended (production):** 1GB RAM, with more gunicorn workers for better performance under load and headroom for traffic spikes.

**Worker configuration:**

The number of gunicorn workers is set with the `--workers` flag in `compose/production/django/start-web.sh`.
The current default is 2 workers.

To increase throughput on a container with more memory, edit that flag.

### Scaling options

For high-traffic deployments, consider:

1. Increasing container memory to 1GB+ and adding more gunicorn workers.
2. Horizontal scaling with multiple web containers behind a load balancer.

## Environment variables

The following environment variables are available, with some required for running AMS.

The client-decidable `AMS_*` settings — `AMS_ENABLED_LANGUAGES`, `AMS_EVENTS_ENABLED`, `AMS_RESOURCES_ENABLED`, `AMS_NOTIFY_STAFF_ORGANISATION_EVENTS`, `AMS_NOTIFY_STAFF_MEMBERSHIP_EVENTS`, and `AMS_REQUIRE_FREE_MEMBERSHIP_APPROVAL` — are documented once, in plain language, in the [settings glossary](../getting-started/settings-glossary.md), rather than repeated here.
An automated check (see [Documentation conventions](../developer/docs-conventions.md#settings-glossary-anti-drift-check)) fails the build if any of them end up duplicated in this table, so the two pages can't drift apart.

| Variable | Requirement | Example Value | Description |
|---|---|---|---|
| `SITE_DOMAIN` | ⚪ Optional | `ams.com` | The domain the website is hosted on. Defaults to `ams.com` — set this explicitly for any real deployment. |
| `SITE_PORT` | ⚪ Optional | `80` | The port number the website is accessible at |
| `ENVIRONMENT` | 🔴 Required in production | `production` | Deployment identifier included in the Django cache key prefix (`ams-<ENVIRONMENT>`). Set a distinct value for every deployment sharing Redis/Valkey, such as `uat` and `production`. |
| `DATA_STORE_CONNECTION_STRING` | ⚪ Optional | `redis://data-store:6379/0` | Redis- or Valkey-compatible connection URL for Django's shared cache. When set, AMS uses it as the cache backend; when unset, caching is disabled (Django's `DummyCache`). Configure a managed Redis/Valkey URL for production if shared caching is needed. Sign-in rate limiting also needs it (see [Security expectations](security.md)). |
| `POSTGRES_HOST` | 🔴 Required | `postgres` | The hostname of the PostgreSQL database server |
| `POSTGRES_PORT` | ⚪ Optional | `5432` | The port of the PostgreSQL database server |
| `POSTGRES_DB` | 🔴 Required | `ams` | The database name of the PostgreSQL database server |
| `POSTGRES_USER` | 🔴 Required | `username` | The name of the user to access the PostgreSQL server |
| `POSTGRES_PASSWORD` | 🔴 Required | `password` | The password of the user to access the PostgreSQL server |
| `DJANGO_SECRET_KEY` | 🔴 Required | `secret-key` | The Django secret key |
| `DJANGO_ADMIN_URL` | 🔴 Required | `admin/` | The URL for the Django admin |
| `DJANGO_ALLOWED_HOSTS` | ⚪ Optional | `*` | The allowed hosts for Django. Defaults to a value scoped to the AMS project's own site — set this explicitly for any real deployment, or Django will reject requests for your domain. |
| `DJANGO_CSP_SCRIPT_SRC` | ⚪ Optional | `https://www.googletagmanager.com,https://plausible.io` | Comma-separated websites that scripts can be loaded from. Only needed if a script in the theme's Custom HTML loads more scripts, as many analytics services do. |
| `DJANGO_EMAIL_ESP` | ⚪ Optional | `mailgun` | The email service provider to send transactional email through. One of `mailgun` (default), `postmark`, `mailtrap` |
| `MAILGUN_API_KEY` | 🔴 Required if `DJANGO_EMAIL_ESP=mailgun` | `redacted-api-key` | The API key for Mailgun |
| `MAILGUN_DOMAIN` | 🔴 Required if `DJANGO_EMAIL_ESP=mailgun` | `sandbox.mailgun.org` | The domain for Mailgun |
| `MAILGUN_API_URL` | ⚪ Optional | `https://api.mailgun.net/v3` | The API URL for Mailgun (EU accounts use the EU URL) |
| `POSTMARK_SERVER_TOKEN` | 🔴 Required if `DJANGO_EMAIL_ESP=postmark` | `redacted-server-token` | The server token for Postmark |
| `MAILTRAP_API_TOKEN` | 🔴 Required if `DJANGO_EMAIL_ESP=mailtrap` | `redacted-api-token` | The API token for Mailtrap |
| `MAILTRAP_SANDBOX_ID` | ⚪ Optional | `123456` | The Mailtrap sandbox/test inbox ID (live sending is used if unset) |
| `AMS_BILLING_SERVICE_CLASS` | ⚪ Optional | `ams.billing.providers.xero.XeroBillingService` | The provider to use for billing. Defaults to Xero, which is why the `XERO_*` variables below are required by default — set this to a non-Xero service class (e.g. `ams.billing.providers.mock.MockBillingService`) to skip them entirely. |
| `AMS_BILLING_EMAIL_WHITELIST_REGEX` | ⚪ Optional | `@domain.com` | Allowed emails to send billing emails to (sends all emails when unset) |
| `XERO_CLIENT_ID` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `redacted-client-id` | OAuth2 client ID from your Xero Custom Connection — see [Billing integration](../developer/billing.md) |
| `XERO_CLIENT_SECRET` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `redacted-client-secret` | OAuth2 client secret from your Xero Custom Connection |
| `XERO_TENANT_ID` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `redacted-tenant-id` | Xero organisation/tenant ID |
| `XERO_WEBHOOK_KEY` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `redacted-webhook-key` | Webhook signing key for validating Xero webhook requests |
| `XERO_ACCOUNT_CODE` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `200` | Default account code for invoice line items |
| `XERO_AMOUNT_TYPE` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `INCLUSIVE` | Tax calculation type: `INCLUSIVE` or `EXCLUSIVE` |
| `XERO_CURRENCY_CODE` | 🔴 Required if `AMS_BILLING_SERVICE_CLASS` is Xero-backed (see note below) | `NZD` | Currency code for invoices |
| `DISCOURSE_REDIRECT_DOMAIN` | ⚪ Optional | `https://forum.ams.com` | The domain of the forum to send users to. Only needed if the forum is enabled — leave unset otherwise. |
| `DISCOURSE_CONNECT_SECRET` | ⚪ Optional | `redacted-secret` | The secret used in SSO Discourse communication. Only needed if the forum is enabled — leave unset otherwise. |
| `DJANGO_MEDIA_PUBLIC_BUCKET_NAME` | 🔴 Required | `public-media` | The name of the bucket used for public media storage |
| `DJANGO_MEDIA_PUBLIC_ENDPOINT_URL` | 🔴 Required | `https://s3.example-provider.com` | Custom URL to use when connecting to public media storage, including scheme |
| `DJANGO_MEDIA_PUBLIC_ACCESS_KEY` | 🔴 Required | `G789DFGH349VH` | Access key used for updating the public media storage |
| `DJANGO_MEDIA_PUBLIC_SECRET_KEY` | 🔴 Required | `DSGF987DGF9D8` | Secret key used for updating the public media storage |
| `DJANGO_MEDIA_PUBLIC_REGION_NAME` | ⚪ Optional | `us-east-1` | Name of the region to use for public media storage |
| `DJANGO_MEDIA_PUBLIC_CUSTOM_DOMAIN` | ⚪ Optional | `https://s3.example-provider.com` | Custom URL to use when connecting to public media storage, including scheme |
| `DJANGO_MEDIA_PRIVATE_BUCKET_NAME` | 🔴 Required | `private-media` | The name of the bucket used for private media storage |
| `DJANGO_MEDIA_PRIVATE_ENDPOINT_URL` | 🔴 Required | `https://private-media.ams.com` | Custom URL to use when connecting to private media storage, including scheme |
| `DJANGO_MEDIA_PRIVATE_ACCESS_KEY` | 🔴 Required | `G789DFGH349VH` | Access key used for updating the private media storage |
| `DJANGO_MEDIA_PRIVATE_SECRET_KEY` | 🔴 Required | `DSGF987DGF9D8` | Secret key used for updating the private media storage |
| `DJANGO_MEDIA_PRIVATE_REGION_NAME` | ⚪ Optional | `us-east-1` | Name of the region to use for private media storage |
| `DJANGO_MEDIA_PRIVATE_CUSTOM_DOMAIN` | ⚪ Optional | `https://private-media.ams.com` | Custom URL to use when connecting to private media storage, including scheme |
| `DJANGO_WAGTAIL_AMS_ADMIN_HELPERS` | ⚪ Optional | `True` | Adds client-admin helper UI to the Wagtail CMS: upload-privacy banners, the page-visibility notice, the homepage welcome panel, and the [Theme Settings Export/Import buttons](../website/reference/theme-customisation.md#save-and-reuse-your-theme). Set to `False` to remove all of these — including Export/Import — with no other effect. |
| `DJANGO_LOG_LEVEL` | ⚪ Optional | `INFO` | Python logging level for production (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). Defaults to `INFO` (or `DEBUG` if `DJANGO_DEBUG=True`). Also sets the default for `SENTRY_LOG_LEVEL` when that variable is not explicitly set. |
| `SENTRY_DSN` | 🔴 Required | `https://123@456.ingest.de.sentry.io/789` | The DSN value for Sentry observability |
| `SENTRY_LOG_LEVEL` | ⚪ Optional | `40` | The level to log at (default `20`) |
| `SENTRY_ENVIRONMENT` | ⚪ Optional | `dev` | The environment value for observability (default `production`) |
| `SENTRY_TRACES_SAMPLE_RATE` | ⚪ Optional | `1.0` | A float of the rate to sample at (default `0.0`) |
| `LOGTAIL_SOURCE_TOKEN` | 🔴 Required | `123456789abcdef` | The application token for Better Stack (Logtail) logging observability |
| `LOGTAIL_INGESTING_HOST` | 🔴 Required | `s123456.eu-nbg-2.betterstackdata.com` | The host for ingesting logs with Better Stack (Logtail) |

### Available values

#### `SENTRY_LOG_LEVEL`

- `50`: Critical
- `40`: Error
- `30`: Warning
- `20`: Info
- `10`: Debug
- `0`: Not set

### Hard requirements today

AMS is designed so opinionated stack choices belong in the provider's own runbook, not here — but a few things are, today, genuinely required by the code itself regardless of platform, so they're stated plainly rather than implied as free choices:

- **PostgreSQL** and an **S3-compatible object store** — the application won't start without database and media storage credentials.
- **Observability** — `config/settings/production.py` reads these with no default, so a deployment can't opt out of either piece today:
    - Error tracking (`SENTRY_DSN` and related settings) uses the [Sentry SDK](https://github.com/getsentry/sentry-python) protocol, not necessarily Sentry.io itself — any Sentry-DSN-compatible provider works (self-hosted Sentry, or a third party that implements the same protocol).
      `config/settings/production.py` currently points this at [Better Stack](https://betterstack.com/)'s own Sentry-compatible error tracking, per its own comment (`# Better Stack (uses Sentry SDK)`).
    - Log ingestion (`LOGTAIL_SOURCE_TOKEN`, `LOGTAIL_INGESTING_HOST`) uses Better Stack's own Logtail SDK (the `logtail-python` package) directly, so this one is specific to Better Stack rather than a portable protocol.
    - In practice, one Better Stack account covers both today — but the two settings are separate integration points, not inherently tied to the same vendor.
- **Xero** (`XERO_CLIENT_ID`, `XERO_CLIENT_SECRET`, `XERO_TENANT_ID`, `XERO_WEBHOOK_KEY`, `XERO_ACCOUNT_CODE`, `XERO_AMOUNT_TYPE`, `XERO_CURRENCY_CODE`) is only a hard requirement while `AMS_BILLING_SERVICE_CLASS` resolves to a Xero-backed service — `ams.billing.providers.xero.XeroBillingService` (the default) or `ams.billing.providers.xero.MockXeroBillingService`. `config/settings/production.py` reads the seven `XERO_*` variables with no default only inside that check, mirroring how `DJANGO_EMAIL_ESP` gates `MAILGUN_*`/`POSTMARK_*`/`MAILTRAP_*`. Set `AMS_BILLING_SERVICE_CLASS` to a non-Xero service class (e.g. `ams.billing.providers.mock.MockBillingService`) to deploy without any `XERO_*` variable set.
  Transactional email is no longer an example of a hard requirement either: as of commit `0438752`, `DJANGO_EMAIL_ESP` makes it a pluggable choice of `mailgun`/`postmark`/`mailtrap` instead.

## Deployment steps

During the deployment, there is a Django management command `deploy_steps` that will perform the following steps:

1. Migrate the database.
2. Check required CMS pages are present.

## Upgrading AMS

Each release is published as an image tagged with its version, for example `ghcr.io/digital-technologies-teachers-aotearoa/ams-django:1.9.1`.
Only the latest release gets security fixes, so upgrade to each new release promptly.

1. Read the [release notes](https://github.com/digital-technologies-teachers-aotearoa/ams/releases) for every release after your current version.
    Look for anything that needs action from you, such as a new required service or environment variable.
2. Back up the database and media (see [Backup & restore](backup-restore.md)).
3. Make any changes the release notes call for.
4. Deploy the new image tag, making sure `deploy_steps` runs as part of the deployment.
    It applies any database migrations.
5. Check the site loads and you can sign in.

Migrations can change the database in ways the previous version can't read.
To roll back, deploy the previous image tag and restore the backup from step 2.

## Scheduled tasks

AMS has no persistent background worker process — there's no task queue to run.
The one piece of scheduled work today is Xero invoice syncing: `python manage.py fetch_invoice_updates` should be run periodically (every 15 minutes in the provider's own stack) as a fallback for any Xero webhook that doesn't arrive.
Run it however your platform schedules one-off commands (a cron job, or a platform feature like DigitalOcean App Platform's scheduled jobs — see the [worked example](provisioning-runbook.md#2-server-setup-digitalocean-app-platform) for that specific setup) — it only applies if Xero billing is enabled.

## Email service providers

AMS sends transactional email through [Anymail](https://anymail.readthedocs.io/en/stable/), selected with `DJANGO_EMAIL_ESP`.
Three providers are supported:

- **Mailgun** (default) — after setting up a domain in Mailgun, two credentials are required: a Sending Key for the Django website, and an SMTP credential for the Discourse server (if the forum is enabled).
- **Postmark** — requires a Server API Token (`POSTMARK_SERVER_TOKEN`).
- **Mailtrap** — requires an API Token (`MAILTRAP_API_TOKEN`); mainly useful for testing, since it can sandbox sent mail instead of delivering it.
