# Security assurance case

This page explains why we believe AMS meets its security requirements.
The requirements themselves, and what AMS leaves to the host, are in [Security expectations](../hosting/security.md).

The argument has four parts: the threats are known, the trust boundaries are clear, the design follows secure design principles, and common weaknesses are countered.
Update this page when a change affects any of them.

## Threat model

What needs protecting:

- Members' personal information, and their membership and billing records.
- Accounts, especially those of administrators.
- Files and pages that only members should see.
- The website's content and availability.
- Secrets, such as `DJANGO_SECRET_KEY` and the Xero credentials.

Who might attack it:

| Attacker | What they can do | Main defences |
| -------- | ---------------- | ------------- |
| Anonymous visitor | Send any request to the public website | Input validation, permission checks, rate limits, CSRF protection |
| Signed-in user | Use their own account to reach someone else's data | Permission and membership checks on each view |
| Someone on the network | Read or change traffic | HTTPS, HSTS, secure cookies |
| Someone impersonating Xero or Discourse | Send forged webhooks or sign-on requests | HMAC-SHA256 signatures |
| Supplier of a compromised dependency | Run code in the build or the website | Lockfiles with hashes, pinned images and actions, nightly scans |

Administrators and the host are trusted, so attacks by them are out of scope.

## Trust boundaries

```mermaid
graph LR
    Browser -->|HTTPS| Proxy[Host's proxy]
    Discourse -->|Signed sign-on| Proxy
    Xero -->|Signed webhooks| Proxy
    subgraph Host's private network
        Proxy --> AMS
        AMS --> Database
        AMS --> Cache
    end
    AMS -->|HTTPS| Storage[File storage]
    AMS -->|HTTPS| Services[Xero, email, error tracking and logs]
```

- **Browser to AMS:** nothing from a browser is trusted.
  Django forms and models validate input, and views check permissions on the server.
- **Xero and Discourse to AMS:** requests are only acted on if their signature is valid.
- **AMS to the database and cache:** these are trusted, and must only be reachable by AMS.
- **AMS to other services:** HTTPS connections verify certificates.
- **Administrators to the website:** administrators can publish content, and add CSS and HTML to every page through the theme.
  Only users with the `cms.change_themesettings` permission can change the theme.

## Secure design principles

| Principle | How AMS applies it |
| --------- | ------------------ |
| Economy of mechanism | Authentication, sessions, CSRF protection and password storage come from Django and django-allauth, not custom code |
| Fail-safe defaults | Production settings are secure unless changed, and required secrets have no default |
| Complete mediation | Permissions are checked on the server for each request |
| Open design | The code and this page are public, and security doesn't depend on hiding them |
| Separation of privilege | Users can require a second factor to sign in to their account |
| Least privilege | The container runs as an unprivileged user, and CI jobs only get the permissions they need |
| Least common mechanism | Public and private files are kept in separate storage buckets |
| Psychological acceptability | Protections such as signed file links and secure cookies need nothing from users |
| Limited attack surface | The production image has no package manager, and optional modules are turned off by default |
| Input validation with allowlists | Rich text is checked against a list of allowed HTML, rather than a list of blocked HTML |

## Common weaknesses

These are the [OWASP Top 10 (2021)](https://owasp.org/Top10/2021/) categories.

| Weakness | How it is countered |
| -------- | ------------------- |
| Broken access control | Permission and membership checks on views, CSRF protection, and expiring links to private files |
| Cryptographic failures | HTTPS with HSTS, Argon2 passwords, and no custom cryptography |
| Injection | Django's ORM for queries, template escaping, HTML allowlist, and a Content Security Policy that blocks injected scripts outside the CMS |
| Insecure design | This threat model, and review of changes through pull requests |
| Security misconfiguration | Secure production settings, and end-to-end tests that run the production image |
| Vulnerable and outdated components | Daily Dependabot checks and nightly Trivy scans |
| Identification and authentication failures | Verified email addresses, password validators, sign-in rate limits, and optional two-factor sign-in |
| Software and data integrity failures | Hash-checked dependencies, images pinned by digest, and signed webhooks |
| Security logging and monitoring failures | Errors and logs are sent to the host's error-tracking and log services |
| Server-side request forgery | Embeds only fetch from Wagtail's list of known providers |

## How it is checked

- Django, Jest and end-to-end tests run on every pull request.
- Ruff's security rules run on every pull request, and Semgrep runs on every pull request and nightly.
- Trivy and OSSF Scorecard run nightly.

## Known gaps

- The PostgreSQL connection uses TLS if the server offers it, but doesn't require it or verify the certificate.
  Keep the database on a private network.
- The CMS allows inline scripts, as Wagtail's admin needs them.
- The Django admin loads jQuery UI from Google's CDN, without checking its hash.
- Release images aren't signed.
- The limits in [What AMS doesn't protect against](../hosting/security.md#what-ams-doesnt-protect-against) also apply.
