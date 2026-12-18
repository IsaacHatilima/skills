# Laravel Go

Applies to: a Go application whose `go.mod` requires `go.laravel.com`. Check the module that owns the changed package, including inside a Go workspace.

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `laravel-go/architecture` | spec-writer, builder, reviewer-code |  | Place a feature or change how a domain shares code. |
| `laravel-go/handlers` | spec-writer, builder, reviewer-code, reviewer-security |  | Routes, middleware, binding, sessions, handlers or HTTP responses change. |
| `laravel-go/validation` | spec-writer, builder, reviewer-code, reviewer-security |  | An endpoint accepts input or query parameters, including filters, files and partial updates. |
| `laravel-go/actions` | spec-writer, builder, reviewer-code |  | A domain operation, query, transaction or result changes. |
| `laravel-go/policies` | spec-writer, builder, reviewer-code, reviewer-security |  | Access to a resource, an ability or a permission prop changes. |
| `laravel-go/models` | spec-writer, builder, reviewer-code |  | Models, relationships, factories, value types or eager loading change. |
| `laravel-go/migrations` | spec-writer, builder, reviewer-code |  | Schema, migration registration or a backfill changes. |
| `laravel-go/jobs` | spec-writer, builder, reviewer-code |  | A job, event, listener, schedule or durable workflow changes. |
| `laravel-go/frontend` | spec-writer, builder, reviewer-code, reviewer-ux, reviewer-ui |  | Inertia pages, forms, links, props or shared UI change. |
| `laravel-go/tests` | spec-writer, builder, reviewer-code |  | Behaviour changes, including access rules and background work. |
| `laravel-go/security` | builder, reviewer-security, approver |  | A trust boundary or deployment setting changes. The security reviewer uses it for each Go review. |
| `laravel-go/tooling` | builder, reviewer-code |  | Go code, frontend checks or CI change. |

## Project skills

Select the relevant starter skills from the app's `.agents/skills/<name>/SKILL.md` when present. Record their resolved paths for the same roles. Read `writing-laravel-go-apps` for backend work, `validation-and-input` for inputs, `auth-and-authorization` for sessions and policies, `database-and-models` for persistence, `queues-and-workflows` for jobs, `testing-laravel-go-apps` for tests and `inertia-frontend` for UI. Select `upgrading-laravel-go` for an actual framework upgrade.

The app's explicit instructions take precedence. These skills define the domain layout where starter examples put rules, queries or writes inside handlers. Use the project's version of the framework for API behaviour. From its module root, `.agents/skills/writing-laravel-go-apps/scripts/docs-path.sh` locates the guides. Without the script, use `go list -m -f '{{.Dir}}/docs' go.laravel.com`. For TypeScript changes also consult the installed TypeScript index.

## Scaffolding

Plan only the operations the feature needs. Build the tree in `architecture` by hand unless the app provides a compatible Go generator. The Rust `domain-driver make:feature` command does not generate this tree. Use the app's Laravel commands for migrations and jobs. Include registry edits, route names and test files in the plan.

## Factory setup

- Run checks from the Go module root. See `tooling` for formatting, vet, tests and frontend scripts. Use the app's own bootstrap, driver and environment settings.
- Give each job a distinct disposable database. In `factory/checks.sh`, after any environment copy, set `export DATABASE_URL="<server URL>/${FACTORY_JOB_DATABASE:-factory_checks}"`. Preserve the driver's required URL options. Confirm the effective connection in `bootstrap/app.go` and `tests/tests.go`, including config or test overrides. Never reuse development or production data.
- For a verified disposable local job target, `DATABASE_URL="<server URL>/<job database>" go run . migrate --force` creates a missing PostgreSQL or MySQL database and migrates it when the account has permission. For browser checks build the assets and start the app with `DATABASE_URL="<server URL>/<job database>" SERVER_HOST=127.0.0.1 SERVER_PORT=<port> go run .` using the assigned port. HTTP tests run in process.
- With the starter's `laraveltest.RefreshDatabase`, a PostgreSQL or MySQL database named `job_42` gets copies named `job_42_test_1`, `job_42_test_2` and so on. Adapt Factory's cleanup to match exactly `{name}` and `^{name}_test_[0-9]+$` after the workers exit. SQLite tests use a fresh in-memory database per client. An explicit database URL in the options' config can use the configured database directly. Check the installed `testing.md` before adapting the recipe.
- For local TLS termination, trust only the actual proxy addresses in `m.Proxies` in the middleware callback in `bootstrap/app.go`. Check the scheme and host of a redirect through the proxy as well as directly on the job port.

## Review notes

A feature's action and validation files are deliberate even for short operations. Flag an inline form, rule, query or write in `handler.go`, a policy that trusts client data, or an import back into the parent handler package. Check that the route, ability, typed input, action result and test agree on whose data is visible.
