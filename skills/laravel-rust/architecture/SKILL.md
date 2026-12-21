---
name: architecture
description: "Use when placing new Laravel Rust behaviour, starting a feature, naming a module, function or type, planning a refactor, or reviewing where authorization, validation, queries, and responses belong."
---

# Architecture

Applies to: `src/**`, `database/migrations/**`, `resources/js/pages/**` and `tests/**`.

Use the project's instructions and sibling files first. For new work, group files by domain **within each layer**. The official `writing-laravel-rust-apps` skill covers framework APIs and the rest of the application. Use the paths below when its examples or a generator put validations and actions elsewhere. Leave unrelated legacy modules alone.

## Where things live

| Responsibility | Path | Skill |
|---|---|---|
| Routes, resource verbs and middleware groups | `src/routes/web.rs` or `src/routes/api.rs` | `handlers` |
| Guards shared by several routes | `src/http/middleware/<guard>.rs` | `handlers` |
| HTTP extraction, session state, redirects, Inertia and JSON | `src/http/handlers/<domain>/<responsibility>.rs` | `handlers` |
| Request authorization, rules, transforms and query parameters | `src/http/validations/<domain>/<operation>_validation.rs` | `validation` |
| Business decisions, queries, writes, transactions and dispatch | `src/actions/<domain>/<operation>_action.rs` | `actions` |
| Columns, relationships, hooks, scopes, value enums, policy and factory | `src/models/<model>.rs` | `models`, `policies` |
| Schema and indexes | `database/migrations/<timestamp>_<name>.rs` | `migrations` |
| Pages and local components, hooks and types | `resources/js/pages/<Domain>/<Feature>/` for grouped pages | `frontend` |
| Background work | `src/jobs/`, `src/listeners/` and queued mail | `jobs` |
| Feature tests | `tests/<domain>/main.rs` and its test modules, or a single `tests/<resource>.rs` | `tests` |

## Start with a responsibility

For registration, profile settings and login, use the `auth` domain. Add files directly where they belong. Skip `domain-driver make:feature` for this layout. Its nested handler folders and generated CRUD operations describe a different structure.

```text
src/
  actions/auth/
    mod.rs
    login_action.rs
    register_action.rs
    update_profile_action.rs
  http/
    handlers/auth/
      mod.rs
      login.rs              create, store
      logout.rs             destroy
      register.rs           create, store
      profile.rs            edit, update
    validations/auth/
      mod.rs
      login_validation.rs
      register_validation.rs
      update_profile_validation.rs
  models/
    user.rs
    profile.rs
resources/js/pages/Auth/
  Login/Create.tsx
  Register/Create.tsx
  Profile/Edit.tsx
tests/auth/
  main.rs
  login.rs
  register.rs
  profile.rs
```

- A handler file owns one responsibility. Keep a form and its submission together. Split independent operations such as login and logout, or enabling and disabling two-factor authentication. Use `index`, `show`, `create`, `store`, `edit`, `update` and `destroy`. A standalone page such as `dashboard.rs` can stay at the handler root.
- Put each action and validation in its domain from the first caller. Name functions for the operation (`register_user`, `verify_login`, `update_profile`) and inputs for what they represent (`Registration`, `Login`, `UpdateProfile`). Use snake_case files and PascalCase Inertia paths.
- Declare each directory in its parent module. `src/lib.rs` exposes `actions` and `http`. `src/http/mod.rs` exposes `handlers`, `middleware` and `validations`. The next level declares `pub(crate) mod auth;` in actions and `pub mod auth;` in handlers and validations. Keep the domain's `mod.rs` for wiring.

| Domain module | Registration example |
|---|---|
| `src/http/handlers/auth/mod.rs` | `pub mod register;` |
| `src/http/validations/auth/mod.rs` | `mod register_validation;` then `pub use register_validation::Registration;` |
| `src/actions/auth/mod.rs` | `mod register_action;` then `pub(crate) use register_action::register_user;` |

## Follow the request

1. Group routes by access requirements. Use middleware for repeated guards, model policies for record permissions and the input type for body authorization and validation. Authorize reads in the handler when needed.
2. Extract `Valid(input): Valid<Registration>` last. **Pass the validated struct intact by reference** with any separate context the operation needs. For example, `register_user(&verification, &input).await?` or `update_profile(&mut user.profile, &input).await?`. Keep submitted fields together even for a single-field form.
3. The action names each writable column explicitly. A registration can create a user and its profile in one transaction, link the profile to the new user, and queue verification. Confirmation fields stay out of both writes. Return the result the caller needs.
4. The handler logs the user in, changes session state, flashes feedback and returns the response as appropriate. A render using already-loaded data or a session-only operation needs no placeholder action. Add an input only for actual fields, filters or an authorization rule.
5. For a job, command or shared operation, choose parameters from the actual callers. A model, token, slice of IDs or domain value can be sufficient. Keep the action in its domain. See `actions` for the boundary between an HTTP form and reusable work.

## Other shared code

- Reuse already-loaded relationships. When a session provider loads the profile, middleware and handlers can use `user.profile` directly. Route binding, session providers, validation rules and framework services handle their own lookups. Put application queries in actions.
- Keep a custom rule beside the validation that uses it and move a reused rule to `src/rules.rs` or `src/rules/`. Shared model behaviours belong in `src/models/concerns/`. Keep page helpers beside the page until another feature needs them.
- Read configuration through `src/config/` sections using `Section<Stripe>` or `laravel::config().section::<Stripe>()`. Use the app's conventions for user-facing text.

## Verify

Trace a request from route to handler, validation, action, model and response. Check module visibility, route parameter names, every column written and the serialized page props. Exercise the access rules, success, failure and any queued effects through the project's tests. Run the project's format, lint and type checks (see `clippy`).
