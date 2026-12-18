---
name: security
description: "Use when reviewing Laravel Go authorization, input and data exposure, passwords, sessions, tokens, webhooks, uploads or deployment settings."
---

# Laravel Go security

Applies to: `bootstrap/app.go`, `routes/`, `handlers/`, `models/`, `services/`, background work, Inertia props and environment configuration.

Pair with `auth-and-authorization` and `writing-laravel-go-apps`. Check the installed guides for the surface being changed. Start at the route or worker and follow a real input to the data or effect it can reach.

## Check the full path

- Confirm the route's actual guard and middleware. `auth.Session[models.User]{}` makes an actor available to web requests. Put protected routes behind `auth.Authenticate{}`. For APIs configure the intended request guard and verify an unauthenticated JSON request is rejected.
- Check every record permission in `policy.go` and enforce it before disclosing protected values. For nested routes scope the child to its parent. Apply actor or tenant constraints to reads, counts, exports and updates. Test cross-tenant access with a real second user.
- Inspect every accepted field in `validation/` and every assignment in `actions/`. Source ownership, tenant and ordinary account privilege fields from trusted state. Check separate administrative operations for explicit authority. An existence rule does not grant access.
- Bind SQL values. Map user-selectable ordering, column names and directions to constants. Group search alternatives under the ownership constraint. Cover a filter that matches another user's row.
- Trace serialization into Inertia, JSON, events and job payloads. Hide secrets with `json:"-"`, project the needed fields and inspect loaded relations. Check logs, validation feedback, old input and shared props too. Add app-specific sensitive fields to `DontFlash` as described in `errors.md`.

## Credentials and sessions

Use `hash.Make(ctx, password)` when registering a user. Apply the installed password rules and confirmation in the input file. Keep credentials out of normalization and logging. Use the framework's login and logout functions and verify changes to session state. For versions with `auth.AttemptThrottled`, test the returned login field error when the limit is reached. Treat route-level throttling separately. Limit reset, verification and upload routes according to the app's abuse risks.

Check bearer credentials for scope, expiry and revocation. Keep verification-only tokens hashed at rest and use the application's encryption facility for secrets it must recover. Keep production keys outside source control and frontend bundles.

## Browser and provider boundaries

- Keep `middleware.ValidateCSRFToken` on cookie-authenticated writes. For a provider callback without a browser session, prefer an API route. Scope any necessary CSRF exception to that callback. Verify the provider's signature over the exact required bytes, freshness and replay protection before any side effect. Handle duplicate deliveries idempotently.
- Review `middleware.HandleCORS` paths when the API prefix changes. For credentialed browser calls list the trusted origins explicitly. Keep server-side authentication and authorization on the endpoint.
- Render user text through escaped JSX. Sanitize explicitly supported rich content before rendering HTML. Validate redirect destinations against the app's allowed hosts.
- Validate `*web.Upload` fields with content and size rules. For lists bound the count and check each item. Use server-generated paths, keep private objects off the public disk and authorize downloads. Test a deceptive extension, excessive size and another user's download.

## Deployment

Check `deployment.md`, `middleware.md`, `session.md` and `configuration.md`. Verify production mode, debugging disabled, a deployment-specific key, HTTPS URLs and secure session cookies. Check `APP_URL`, trusted hosts and `m.Proxies` against the actual ingress. A proxy terminating TLS must be trusted for forwarded scheme and IP information to be meaningful. Limit trust to networks the deployment controls.

Verify generated links and redirects through the real proxy when applicable. In-process feature tests cannot establish the deployed proxy configuration. Report the reachable path, effect and evidence for each finding and distinguish unverified deployment assumptions.
