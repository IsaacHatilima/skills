# Laravel Rust

Applies to: a package whose `Cargo.toml` depends on the `laravel-rust` crate.

Select by the code actually changed, and choose the skills whose documented scope matches the task, not every skill.

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `laravel-rust/architecture` | spec-writer, builder, reviewer-code |  | Placing handlers, validations, actions, models and pages by domain for any app change. |
| `laravel-rust/handlers` | spec-writer, builder, reviewer-code, reviewer-security |  | Handlers or routes change, including route groups and middleware such as Authenticate, RedirectIfAuthenticated and Throttle, and login and register. |
| `laravel-rust/validation` | spec-writer, builder, reviewer-code, reviewer-security |  | An input or query struct, its rules, or who may submit it changes. |
| `laravel-rust/actions` | spec-writer, builder, reviewer-code |  | An operation, its input, database writes or queued effects change. |
| `laravel-rust/models` | spec-writer, builder, reviewer-code |  | A model, its owner, relationships, scopes, factory or value enums change. |
| `laravel-rust/migrations` | spec-writer, builder, reviewer-code |  | A migration, table, column, index or foreign key changes. |
| `laravel-rust/policies` | spec-writer, builder, reviewer-code, reviewer-security |  | A model policy, middleware guard or authorization check changes. |
| `laravel-rust/frontend` | spec-writer, builder, reviewer-code, reviewer-ux, reviewer-ui |  | Inertia React pages, props, forms, links, pagination or flash messages change. |
| `laravel-rust/jobs` | spec-writer, builder, reviewer-code |  | Queued jobs, events, listeners, or queued mail or notifications change. |
| `laravel-rust/tests` | spec-writer, builder, reviewer-code |  | Any behaviour change: the test layers and the owner, other-user and guest access matrix the criteria name. |
| `laravel-rust/security` | builder, reviewer-security, approver |  | Authentication, sessions, passwords, tokens, privileged fields, raw SQL, uploads, webhooks or other trust boundaries change. Reviewer-security reads it for every reviewed change. |
| `laravel-rust/clippy` | builder, reviewer-code |  | Any Rust or frontend code changes: rustfmt, Clippy, and the frontend lint and type checks. |

## Project skills

Each `laravel-rust/*` skill names the official Laravel Rust skill it builds on, in the project's `.agents/skills/<name>/SKILL.md` (for example `auth-and-authorization`, `validation-and-input`, `database-and-models`, `inertia-frontend`, `queues-and-workflows`, `testing-laravel-rust-apps`, `writing-laravel-rust-apps`). Select the official skill alongside its `laravel-rust` skill, for the same roles, when the task is in its area, and record the main checkout's absolute path. Where the two differ, the `laravel-rust` skill says which one wins.

For registration and login, select `architecture`, `handlers`, `validation`, `actions`, `security`, `tests`, `frontend` and `clippy`, plus the corresponding official skills. Add `jobs` for queued verification or reset mail and `models` and `migrations` when changing the account or profile schema.

## Scaffolding

Plan files by domain within each layer (see `laravel-rust/architecture`). Create them directly. Skip `domain-driver make:feature` and its nested CRUD layout. Follow explicit project conventions when extending an existing app.

- **Spec writers** name the route, middleware, handler responsibility, any typed input or query, the operation, its column mappings, page and tests. Include the relevant `mod.rs` declarations.
- **Builders** keep a form and submission in `src/http/handlers/<domain>/<responsibility>.rs`. Add `src/http/validations/<domain>/<operation>_validation.rs` and `src/actions/<domain>/<operation>_action.rs` as needed. Group auth pages under `resources/js/pages/Auth/`.

## Factory setup

- **Tests and the `.env` database.** Laravel Rust's test runner creates its databases next to the one in `DATABASE_URL`, as `<database>_1` to `_N`, so checks must never run against the development database in `.env`. Point them at the job's database by exporting the URL after any `.env` copy, which overrides `.env` in Laravel Rust: `export DATABASE_URL="<server URL>/${FACTORY_JOB_DATABASE:-factory_checks}"`.
- **Job database.** `DATABASE_URL=<server URL>/<job database> cargo run -- migrate` creates the database and runs the migrations, and the app starts with the same `DATABASE_URL` plus its port setting. The drop command must also drop the copies the test runner makes, `{name}_1` to `{name}_N`, or each job leaves them behind. For Postgres:

  ```bash
  set -o pipefail; psql "<server URL>/postgres" -Atc "SELECT datname FROM pg_database WHERE datname = '{name}' OR datname ~ '^{name}_[0-9]+$'" | while read -r db; do psql "<server URL>/postgres" -qc "DROP DATABASE IF EXISTS \"$db\"" || exit 1; done
  ```

- **Local proxy.** When `APP_URL` is `https://` or a local domain that a proxy such as Caddy, Herd or Valet serves, the app must trust the proxy: `middleware.trust_proxies(["127.0.0.1", "::1"])` (see `laravel-rust/security`). The in-process test client can't catch a missing one.

## Review notes

- Check responsibilities and imports across the three domain directories. Simple renders, session changes and framework-only calls need no empty structs or pass-through actions.
- HTTP-only actions borrow the complete validated input plus independent context. Flag handlers that unpack fields into positional arguments and writes that automatically fill columns from requests. Shared operations use the models, IDs, collections or domain values their callers need.
- Check route middleware, input authorization and model policies. Verify that actions scope reads, set ownership from trusted context and queue slow side effects.
