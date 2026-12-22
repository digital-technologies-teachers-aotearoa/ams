# Security expectations

**Who this page is for:** the provider — the person or team deploying and maintaining an AMS instance.

This page sets out what security AMS provides, what it relies on the host for, and what it doesn't protect against.
To report a vulnerability, follow the [security policy](https://github.com/digital-technologies-teachers-aotearoa/ams/blob/main/SECURITY.md).
For why we believe AMS meets these expectations, see the [security assurance case](../developer/assurance-case.md).

## What AMS provides

### Accounts and sign-in

- Users must verify their email address before they can use their account.
- Passwords are stored with Argon2, and must pass Django's password validators: a minimum length, not a common password, not entirely numeric, and not too similar to the user's details.
- Users can turn on two-factor sign-in with an authenticator app (TOTP) from their account.
- Sign-in, sign-up and password reset are rate limited, for example 5 failed sign-ins per account every 5 minutes.
  This only works when a data store is configured (see [What the host is responsible for](#what-the-host-is-responsible-for)).

### Access control

- Pages and actions check that the user is signed in and has the required permission or active membership before showing protected content.
- Private files are served through signed links that expire after an hour.

### Web protections

With the production settings:

- HTTP requests are redirected to HTTPS, and HSTS tells browsers to only use HTTPS for the next year.
  This includes subdomains, unless `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` is `False`.
- A Content Security Policy only allows scripts from the website itself, from `DJANGO_CSP_SCRIPT_SRC`, or in the theme's Custom HTML.
  The Django admin also loads jQuery UI from Google's CDN.
- Session and CSRF cookies are marked `Secure`, and the session cookie is `HttpOnly`.
- Forms are protected against cross-site request forgery (CSRF).
- Pages can't be shown in frames on other sites (`X-Frame-Options: DENY`), and browsers are told not to guess content types.
- Templates escape output by default, and rich text in event and resource descriptions is cleaned against an allowlist of HTML.

### Integrations

- Xero webhooks are rejected unless their HMAC-SHA256 signature matches `XERO_WEBHOOK_KEY`.
- Discourse sign-on payloads are signed and checked with `DISCOURSE_CONNECT_SECRET`.

### The container and its dependencies

- The production image is based on distroless Debian and runs as an unprivileged user (see [What the image contains](deployment.md#what-the-image-contains)).
- Python and JavaScript dependencies are installed from lockfiles with checked hashes.
- The code, dependencies and image are scanned nightly for known vulnerabilities.
- Only the latest release gets security fixes.

## What the host is responsible for

- **HTTPS:** terminate TLS at the load balancer or reverse proxy, with a modern TLS configuration, and pass `X-Forwarded-Proto` to AMS.
- **Secrets:** keep `DJANGO_SECRET_KEY`, `XERO_WEBHOOK_KEY`, `DISCOURSE_CONNECT_SECRET`, storage keys and email service tokens in the platform's secret storage.
  Use a long random value for `DJANGO_SECRET_KEY` and a hard-to-guess `DJANGO_ADMIN_URL`, and replace any secret that may have leaked.
- **Allowed hosts:** set `DJANGO_ALLOWED_HOSTS` to the site's own domains only.
- **Data store:** set `DATA_STORE_CONNECTION_STRING` in production.
  Without it, caching is disabled, and the sign-in rate limits have nowhere to count attempts, so they don't apply.
- **Database and file storage:** restrict access to AMS, keep the private media bucket private, and use the provider's encryption at rest.
- **Backups:** back up the database and media regularly, and test restoring them (see [Backup & restore](backup-restore.md)).
- **Updates:** deploy each new release promptly (see [Upgrading AMS](deployment.md#upgrading-ams)).
- **Monitoring:** error reports and logs go to your error-tracking and log sinks, so restrict who can read them.
- **Admin accounts:** only give staff and superuser access to people who need it, and ask them to turn on two-factor sign-in.

## What AMS doesn't protect against

- **Trusted administrators:** superusers and CMS administrators can see all member data and change site content, settings and theme.
  A compromised administrator account means a compromised site.
- **Two-factor sign-in isn't required** for any role, including administrators.
- **Compromised hosting or third-party services:** AMS relies on the security of its host, database, file storage, email service provider, Xero and Discourse.
- **Denial of service:** apart from the sign-in rate limits, AMS has no protection against floods of requests; use your platform's or CDN's protection.
- **Inline scripts in the CMS:** Wagtail's admin needs them, so the Content Security Policy allows them on CMS pages.
- **Styles, images, fonts and embeds from other websites:** the Content Security Policy allows these from any HTTPS address, as administrators can add them.
- **No encryption at rest by AMS itself:** data is stored as-is in the database and file storage, which rely on the host's encryption.
- **Uploaded files aren't scanned for malware.**
