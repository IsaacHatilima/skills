# Laravel PHP

Applies to: a Laravel (PHP) app, with `artisan` at its root and `laravel/framework` in `composer.json`, including its `resources/js` frontend.

Select by the code actually changed, and choose the skills whose documented scope matches the task, not every skill.

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `laravel-php/architecture` | spec-writer, builder, reviewer-code |  | Any change under `app/`: where behaviour goes, the FormRequest → Data → action → repository → controller flow, class naming and attributes. |
| `laravel-php/controllers` | spec-writer, builder, reviewer-code, reviewer-security |  | Controllers or routes change, including the agreed single-action or resource format, route names, nested bindings and controller middleware. |
| `laravel-php/requests` | spec-writer, builder, reviewer-code, reviewer-security |  | A FormRequest, its rules, its authorization, or query parameters such as filters, sorting and pagination change. |
| `laravel-php/data` | spec-writer, builder, reviewer-code |  | Input Data classes and their field normalisation, output Resources, or the frontend-facing shape of a model change, including partial updates. |
| `laravel-php/actions` | spec-writer, builder, reviewer-code |  | An action or operation service changes. |
| `laravel-php/repositories` | spec-writer, builder, reviewer-code |  | Database queries, writes, relation loads, list search and filters, locks or transactions change, or persistence moves out of an action. |
| `laravel-php/models` | spec-writer, builder, reviewer-code |  | An Eloquent model, its casts, relationships, scopes, fillable columns or PHPDoc properties change. |
| `laravel-php/enums` | spec-writer, builder, reviewer-code |  | A PHP enum used by a model, or its stored values, labels, validation or select options change. |
| `laravel-php/migrations` | spec-writer, builder, reviewer-code |  | A migration, table, column, index, foreign key or schema backfill changes. |
| `laravel-php/eloquent-strictness` | builder, reviewer-code |  | Eloquent strict mode is enabled, or the change fixes a lazy-loading, missing-attribute or discarded-attribute violation or an N+1 query. |
| `laravel-php/api-responses` | spec-writer, builder, reviewer-code, reviewer-security |  | A JSON API endpoint, its response envelope or pagination output, or how API errors are rendered changes. |
| `laravel-php/jobs` | spec-writer, builder, reviewer-code |  | Queued jobs, listeners, or background work such as exports, reports, webhooks, imports and notifications change. |
| `laravel-php/frontend` | spec-writer, builder, reviewer-code, reviewer-ux, reviewer-ui |  | React or Inertia pages, page props, Wayfinder routes, forms or shared UI in `resources/js` change. |
| `laravel-php/tests` | spec-writer, builder, reviewer-code |  | Any behaviour change: which Pest unit, feature, action, repository, HTTP and browser tests it needs. |
| `laravel-php/security` | builder, reviewer-security, approver |  | Authorization, policies, authentication, API tokens, CORS, CSRF exceptions, uploads, raw queries, HTML output, rate limits or production configuration change. Reviewer-security reads it for every reviewed change. |
| `laravel-php/phpstan` | builder, reviewer-code |  | Any PHP code changes in a project that runs PHPStan or Larastan. |
| `laravel-php/insights` | builder, reviewer-code |  | Any PHP code changes in a project that runs PHP Insights. |

## Project skills

A Laravel starter kit with `laravel/boost` ships Boost skills in the project's `.agents/skills/<name>/SKILL.md` (and `.claude/skills/`). Select the matching Boost skill alongside its `laravel-php` skill, for the same roles, when the task is in its area, and record the main checkout's absolute path:

| Boost skill | Alongside |
|---|---|
| `laravel-best-practices` | `architecture`, `controllers`, `requests`, `actions`, `repositories`, `models`, `migrations`, `jobs` |
| `fortify-development` | `security` and `controllers`, for login, registration, password reset, email verification, two-factor and passkeys |
| `inertia-react-development` | `frontend` |
| `wayfinder-development` | `frontend` and `controllers`, when frontend code calls routes or controller actions |
| `tailwindcss-development` | `frontend`, when styling changes |
| `testing-best-practices` | `tests` |

Where a Boost skill and a `laravel-php` skill differ, the `laravel-php` skill wins: it records the project's architecture (FormRequest authorization, Data classes, actions over repositories, Resources), which Boost's general advice doesn't know. Boost wins on what the `laravel-php` skills don't cover, such as Fortify's features, Wayfinder's generated API, Inertia v3's client API and Tailwind. Project guidance (`AGENTS.md`, `CLAUDE.md`) wins over both. Never select `deploying-to-cloud` or `infer-conventions` for a job.

## Scaffolding

A Laravel PHP app scaffolds with `php artisan make:*` or the project's own commands, never `domain-driver`, even though `package.json` lists React. Check `php artisan list make` for what the project has. The spec names each command with its flags and turns its output into explicit Keep, Delete and Then lists, as for any generator:

- `make:model <Model> -mf` writes the model, its migration and its factory. Keep all three and rewrite the model as `models` says. `--all` or `-a` adds a resource controller, policy, form requests and a seeder: use it only when the feature keeps them, and delete the rest.
- `make:controller` follows the agreed controller format (see `controllers`): `--invokable` for a single-action controller. `--resource` or `--api` writes every CRUD method, so delete the methods the routes don't register.
- `make:request`, `make:policy <Policy> --model=<Model>`, `make:enum`, `make:job`, `make:listener` and `make:test --pest` write one class each. Keep and fill them.
- `make:data` comes from `spatie/laravel-data` when the project has it (see `data`).
- Actions and repositories have no core generator. Create them by hand, as `actions` and `repositories` lay them out, unless the project or a package provides a command.
- After routes change, regenerate Wayfinder through the project's workflow (see `frontend`).

The builder commits what the commands wrote as `Scaffold <feature> with artisan`. A reviewer treats any generated file the feature doesn't use as a finding: unused resource methods, an empty policy, a seeder, or a request nothing injects.

## Factory setup

- **Tests and the `.env` database.** The starter's `phpunit.xml` sets `DB_CONNECTION=sqlite` and `DB_DATABASE=:memory:`, so its tests never touch the `.env` database. Leave that alone, and don't export `DB_DATABASE` around the test run: an exported variable overrides `phpunit.xml`'s `<env>` entries unless they say `force="true"`. Only a project whose tests use a database server exports `DB_DATABASE=${FACTORY_JOB_DATABASE:-factory_checks}` for them. Laravel's parallel testing then creates `<database>_test_<token>` copies.
- **Job database with SQLite**, the starter's default. Each worktree has its own `database/database.sqlite`, so jobs never share one: `touch database/database.sqlite && php artisan migrate --force` in the worktree creates and migrates it, and `php artisan serve --port=<port>` starts the app against it. No drop command is needed, because removing the worktree removes the file.
- **Job database with a server** (MySQL or Postgres). Create `<job database>` with the server's client, then run `DB_DATABASE=<job database> php artisan migrate --force`, and start the app with `DB_DATABASE=<job database> php artisan serve --no-reload --port=<port>`. Exported variables override `.env`, but without `--no-reload`, `serve` drops them from the server process when a `.env` exists, and the app falls back to the `.env` database. The drop command also drops the parallel-testing copies, `{name}_test_1` to `{name}_test_N`: in the Postgres recipe, match `'^{name}_test_[0-9]+$'`.
- **Local proxy.** When `APP_URL` is `https://` or a local domain that a proxy such as Herd, Valet or Caddy serves, the app must trust the proxy: `->withMiddleware(fn (Middleware $middleware) => $middleware->trustProxies(at: ['127.0.0.1', '::1']))` in `bootstrap/app.php`. Trust only the proxy's own addresses, never `'*'` (see `security`).

## Review notes

- **Layout.** The layers in `architecture` are the design: FormRequest, Data, action, repository, Resource, controller. Never ask to merge them; judge what each class holds.
- **Scaffold.** `domain-driver` output in a Laravel PHP app is a finding.
- **Toasts.** Reviewer-ui and reviewer-ux flag a user-initiated write (create, update, status change, delete) that redirects without flashing `toast` (see `controllers` and `frontend`), and a page that calls `toast()` by hand for a server result.
- **Input normalisation.** Reviewer-code flags a Data factory that leaves a field's letter case to chance, doesn't trim a string field itself (relying on `TrimStrings` alone), trims a password or other secret, or transforms outside `NormalizesInput` (see `data`), and a write test that doesn't assert the normalised value.
- **Access control.** The enforcement points are the FormRequest's `authorize()` with the project's permission API or Gate and policies (see `requests`), controller and route middleware such as `#[Middleware('auth')]`, and route-model binding scoped with `scopeBindings()`.
