---
name: security
description: "Use when reviewing a Laravel Rust change for security, or before deploying: authorization coverage, privileged fields, secrets in props and logs, raw SQL, HTML output, sessions, CSRF exceptions and webhooks, CORS, API tokens, rate limits, uploads, proxies, and production configuration."
---

# Security

Applies to: `src/app.rs`, `src/config/**`, `src/routes/**`, `src/http/**`, `src/actions/**`, `src/models/**`, `database/migrations/**`, `resources/js/**` and `.env*`.

This builds on section 5 of the official `writing-laravel-rust-apps` skill and on `auth-and-authorization`. Use it as a checklist when reviewing a change and before a deploy. Where another skill owns a topic, this one points to it. Read `csrf.md`, `middleware.md`, `session.md`, `rate-limiting.md`, `filesystem.md`, `encryption.md` and `deployment.md` in the installed docs before changing those settings.

## Authorization

- Every route a user can reach runs a check: `Authenticate` or `RedirectIfAuthenticated` on the group, plus a policy for every record (see `policies`). Being logged in isn't authorization, and neither is validation.
- Lists and lookups are scoped to the actor in the action. Nested routes call `.scope_bindings()` (see `handlers`).
- Prefer a 404 to a 403 where a record's existence is private, such as another tenant's data (see `policies`).

## Privileged fields and secrets

- Owner, tenant, team, role, admin and verification columns are never declared on an input struct, so a request can't set them. The action sets them from the actor or a parent model (see `validation`, `actions`).
- Trace `Valid(input)` through the borrowed action parameter to each explicit column assignment. Check that the actor supplies ownership and that validation-only fields, such as `password_confirmation`, never reach a write. Test with forged fields in the request.
- Secrets are `#[serde(skip)]` on the model: password hashes, remember tokens, API token hashes and two-factor secrets. `PasswordHash`, `RememberToken` and `Encrypted<T>` don't implement `Serialize`, so a model with them doesn't compile until they're skipped.
- If a page shouldn't see a column, return a `#[derive(Serialize)]` struct built in the action instead of the model. Loading a relation sends every field the related model serializes (see `models`).
- Store sensitive values that the app must read back, such as a third-party API token, as `Encrypted<String>` in a `text` column. Store API tokens that only need checking as a SHA-256 hash, never as plaintext.
- To rotate `APP_KEY`, move the old key into `APP_PREVIOUS_KEYS`, then run `laravel key:generate --force`. Keep the old key there until every encrypted column has been rewritten.
- Laravel never flashes `password`, `password_confirmation` or `current_password` as old input. List other sensitive fields with `errors.dont_flash([..])`.

## Queries and output

- The query builder and `db::raw!("... {value}")` bind every value. `AssertSqlSafe` embeds SQL verbatim, so it only ever wraps strings built from code, never input.
- Column names can't be bound. A user-chosen sort or filter is an enum on the query struct, and the action maps each variant to a column (see `validation`, `actions`).
- React escapes text in JSX. `dangerouslySetInnerHTML` takes only HTML the server built or sanitized.
- Templates escape `{{ }}`. Use `|safe` and `Html::raw` only for trusted HTML, such as Markdown rendered by a crate that escapes raw HTML in its input.

## Sessions, passwords and tokens

- Laravel's authentication regenerates the session ID and CSRF token on login through `auth.login`, and `auth.logout()` invalidates both. A login flow that doesn't go through `Auth` calls `session.regenerate()?` itself.
- Use a server-side session driver (`database` or `redis`) when logging out must end the session everywhere. A copied `cookie`-driver session stays valid until it expires.
- Set password strength once with a `PasswordRule` registered in `src/app.rs`, and use the `password` rule on every new password, confirmed by a `password_confirmation` field with `same(password)` (see `validation`). Forms that change credentials add `current_password`.
- For sensitive settings, validate `current_password` in `ConfirmPassword`, record the expiry in the session, and apply the confirmation middleware to every protected method. Cover direct writes as well as page visits. Keep the confirmation endpoint outside the guarded group.
- API clients authenticate through a `RequestGuard` behind `Authenticate::via::<ApiTokens>()`. Its tokens are hashed, carry an expiry, and are revocable.
- Keep one session guard for one `User` type. Model roles as columns on `User` and check them in policies (`auth-and-authorization`).

## CSRF and webhooks

- `PreventRequestForgery` protects the `web` group. Never remove it from the group.
- Put the webhook handler under `src/http/handlers/<domain>/` and its route in `src/routes/api.rs`. Routes there get none of the `web` group's middleware: no cookies, no session and no CSRF check. If the route has to live in `web.rs`, exclude only that route with `.without_middleware::<PreventRequestForgery>()`, or list exact prefixes with `PreventRequestForgery::new().except(["stripe/*"])`.
- A webhook handler verifies the provider's signature before calling any action, and rejects a request whose signature is missing or wrong.

## CORS

- CORS answers only the paths in `src/config/cors.rs` (`api/*` by default), and any origin may call them by default. When the API serves a browser app on another origin, list that origin explicitly with `Allowed::only([..])`.
- Set `credentials: true` only for your own front end on a listed origin, and never with an `Any` origin.

## Rate limits

- Throttle login, registration, password reset, verification, two-factor and upload routes more tightly than the rest, each with its own bucket: `Throttle::per_minute(5).bucket("register")`. A throttle counts every request to the route, including ones that are then rejected.
- In `verify_login`, apply the per-email and IP limit before checking credentials, then clear it on success. Hash the normalized email in the key because traces can expose cache keys. The handler passes the IP and `&input` separately (see `actions` and `handlers`). Test repeated failures and a subsequent correct attempt (see `tests`).
- `Throttle` keys signed-in users by user ID and guests by IP. Put it after `Authenticate::via::<..>()` so token users are counted by ID. Guest IPs are only right once trusted proxies are configured (see below).
- A 429 is rendered centrally. Don't build its response by hand.

## File uploads

- Declare uploads as `UploadedFile` fields with content rules. `image` and `mimes(..)` read the bytes, not the name, and `image` rejects SVG. Add `max_kilobytes(..)` and `max_items(..)` for lists. `extensions(..)` only reads the name, so use it only for text formats such as CSV that have no signature.
- Raise `LimitUploads` or `LimitBody` only on the route that needs it, never globally.
- Store files with `.store(directory)`, which generates the name and takes the extension from the content. Never pass `client_name` to `store_as`.
- Private files stay on the private default disk. Serve them through a handler that authorizes first and returns `storage::download(..)`, or a short-lived `storage::temporary_url(..)`. Put only files meant for everyone on the `public` disk.
- Content checks don't prove a file is safe. Before serving user images publicly, decode them with a maintained image crate under size and dimension limits, and re-encode them. Scan other documents as the project's policy requires.
- Upload tests send real bytes: a valid file, a disguised script (`shell.sh.png`), a wrong declared type, a corrupt file, a forbidden format, an oversized file, and a download by a user who mustn't see it.

## Production configuration

- `APP_ENV=production`, `APP_DEBUG=false`, and a production-only `APP_KEY`. Debug mode shows errors, routes and requests to anyone.
- `APP_URL` is the real `https://` origin. `TrustHosts` answers only its host and subdomains, so list other hosts with `trust_hosts([..])`. `SESSION_SECURE_COOKIE` follows an `https` `APP_URL`.
- Behind a load balancer, list its networks with `trust_proxies([..])`. Use `"*"` only when one proxy you control is the only way in, and list every proxy's networks when there's also a CDN.
- The same applies in local development behind a TLS proxy, such as Herd, Valet or Caddy serving `https://app.test` to the app on `127.0.0.1:8000`. Trust the loopback addresses in `src/app.rs`, inside `with_middleware`:

  ```rust
  middleware.trust_proxies(["127.0.0.1", "::1"]);
  ```

  Without it, the app ignores `X-Forwarded-Proto`, so every redirect after a form, including login, register and logout, points at `http://`. The browser blocks that as mixed content without showing an error, so the form seems to do nothing until a reload. The test client can't catch this (see `tests`).
- `SecurityHeaders` stays global (`X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`). If a page must be embeddable, move the middleware into the `web` group and exclude only that route. Add a Content-Security-Policy with `frame-ancestors` in middleware or at the proxy.
- Read environment variables only through `src/config/` sections (see `architecture`).
- Commit `Cargo.lock` and `package-lock.json`, and run `cargo audit` (or `cargo deny check`) and `npm audit` in CI. This is an addition to the official skills, which name no audit tool.

## Logging

- Log security events, such as failed logins, role changes, token creation and revocation, with the actor's ID and the request IP.
- Never log passwords, tokens, session IDs, full request bodies or personal data. Laravel's traces leave query values out, but the paths, cache keys and messages you write are exported as written. Hash personal data that a key needs, such as the email in the login throttle key. Keep secrets out of URLs, and use `#[tracing::instrument(skip_all, fields(user.id = user.id))]` on functions that take sensitive arguments.

## Verify

- **Authorization:** tests cover guest and signed-in access, including the owner and another user for owned records (see `tests`).
- **Props and JSON:** assertions show secrets and unloaded relations are absent (`.missing("blog.user.password")`).
- **Raw SQL:** `grep -rn "AssertSqlSafe\|db::raw!" src` and read each hit. Do the same for `dangerouslySetInnerHTML`, `|safe` and `Html::raw`.
- **CSRF:** the test client marks its requests as same-origin, so a CSRF test sets `.header("origin", "https://evil.example")` and `.header("sec-fetch-site", "cross-site")` itself, then expects a 419 on a `web.rs` route.
- **Routes:** `laravel route:list -v` shows the middleware on each route: `Authenticate`, `Throttle` on sensitive writes, and CSRF everywhere except signed webhooks.
- **Configuration:** check the production environment for each item under "Production configuration", and report anything you couldn't check.
