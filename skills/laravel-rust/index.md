# Laravel Rust

Applies to: a package whose `Cargo.toml` depends on the `laravel-rust` crate.

Select by the code actually changed, and choose the skills whose documented scope matches the task, not every skill.

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `laravel-rust/architecture` | spec-writer, builder, reviewer-code |  | Any change to the app: where behaviour goes, feature folders, and scaffolding a feature with domain-driver. |
| `laravel-rust/handlers` | spec-writer, builder, reviewer-code, reviewer-security |  | Handlers or routes change, including route groups and middleware such as Authenticate, RedirectIfAuthenticated and Throttle, and login and register. |
| `laravel-rust/validation` | spec-writer, builder, reviewer-code, reviewer-security |  | An input or query struct, its rules, or who may submit it changes. |
| `laravel-rust/actions` | spec-writer, builder, reviewer-code |  | An action changes. |
| `laravel-rust/models` | spec-writer, builder, reviewer-code |  | A model, its owner, relationships, scopes, factory or value enums change. |
| `laravel-rust/migrations` | spec-writer, builder, reviewer-code |  | A migration, table, column, index or foreign key changes, including a generated one the feature keeps or deletes. |
| `laravel-rust/policies` | spec-writer, builder, reviewer-code, reviewer-security |  | A policy or authorization check changes, including a generated policy kept or deleted. |
| `laravel-rust/frontend` | spec-writer, builder, reviewer-code, reviewer-ux, reviewer-ui |  | Inertia React pages, props, forms, links, pagination or flash messages change. |
| `laravel-rust/jobs` | spec-writer, builder, reviewer-code |  | Queued jobs, events, listeners, or queued mail or notifications change. |
| `laravel-rust/tests` | spec-writer, builder, reviewer-code |  | Any behaviour change: the test layers and the owner, other-user and guest access matrix the criteria name. |
| `laravel-rust/security` | builder, reviewer-security, approver |  | Authentication, sessions, passwords, tokens, privileged fields, raw SQL, uploads, webhooks or other trust boundaries change. Reviewer-security reads it for every reviewed change. |
| `laravel-rust/clippy` | builder, reviewer-code |  | Any Rust or frontend code changes: rustfmt, Clippy, and the frontend lint and type checks. |

## Project skills

Each `laravel-rust/*` skill names the official Laravel Rust skill it builds on, in the project's `.agents/skills/<name>/SKILL.md` (for example `auth-and-authorization`, `validation-and-input`, `database-and-models`, `inertia-frontend`, `queues-and-workflows`, `testing-laravel-rust-apps`, `writing-laravel-rust-apps`). Select the official skill alongside its `laravel-rust` skill, for the same roles, when the task is in its area, and record the main checkout's absolute path. Where the two differ, the `laravel-rust` skill says which one wins.

For example, register and login select `architecture`, `handlers`, `validation`, `actions`, `security`, `tests`, `frontend` and `clippy`, plus the official `auth-and-authorization` and `validation-and-input`.

## Scaffolding

A Laravel Rust app scaffolds each new feature folder with `domain-driver`'s `make:feature`. Run it through the header's `Tools:` command for it, if the header gives one, never an assumed bare `domain-driver` otherwise. `laravel-rust/architecture` and `laravel-rust/handlers` say what the generator writes and which generated files a feature keeps, rewrites or deletes.

- **Spec:** confirm `cd <worktree> && domain-driver detect` prints `Stack: laravel-rust`, and write each `domain-driver make:feature <feature>/<Entity>` with the flags the feature needs (`-a` adds the model and migration, `-r` leaves out the pages). Then read the skills' guidance on which generated files this kind of feature keeps, rewrites or deletes, and turn it into explicit Keep, Delete and Then lists that name every file and route hint, such as an auth feature's unused model, migration, CRUD actions, pages and policy, and the `resource!` hint behind Authenticate that its real routes replace.
- **Builder:** run `domain-driver` from the app root in the worktree. If it prints a `Stack:` that differs from the spec, stop and write BLOCKED.

## Factory setup

- **Tests and the `.env` database.** Laravel Rust's test runner creates its databases next to the one in `DATABASE_URL`, as `<database>_1` to `_N`, so checks must never run against the development database in `.env`. Point them at the job's database by exporting the URL after any `.env` copy, which overrides `.env` in Laravel Rust: `export DATABASE_URL="<server URL>/${FACTORY_JOB_DATABASE:-factory_checks}"`.
- **Job database.** `DATABASE_URL=<server URL>/<job database> cargo run -- migrate` creates the database and runs the migrations, and the app starts with the same `DATABASE_URL` plus its port setting. The drop command must also drop the copies the test runner makes, `{name}_1` to `{name}_N`, or each job leaves them behind. For Postgres:

  ```bash
  set -o pipefail; psql "<server URL>/postgres" -Atc "SELECT datname FROM pg_database WHERE datname = '{name}' OR datname ~ '^{name}_[0-9]+$'" | while read -r db; do psql "<server URL>/postgres" -qc "DROP DATABASE IF EXISTS \"$db\"" || exit 1; done
  ```

- **Local proxy.** When `APP_URL` is `https://` or a local domain that a proxy such as Caddy, Herd or Valet serves, the app must trust the proxy: `middleware.trust_proxies(["127.0.0.1", "::1"])` (see `laravel-rust/security`). The in-process test client can't catch a missing one.

## Review notes

- **Layout.** domain-driver lays features out as `src/http/handlers/<feature>/` with `handler.rs`, `policy.rs`, `actions/` and `validation/`. Its one-file-per-action layers are the architecture: never ask to collapse them; judge what each file holds.
- **Scaffold.** Any generated file the feature doesn't use is a finding, such as an unused model or `logins` migration, a dead policy, unused CRUD actions or pages, or a `resource!` route behind Authenticate that the feature's real routes replaced.
- **Access control.** The enforcement points are the feature's policy, the input struct's authorization (`#[validate(..)]`), and the route middleware groups (`Authenticate`, `RedirectIfAuthenticated`, `Throttle`).
