# Skill catalog

Any workflow can select skills from this library. Selection depends on its task and required capabilities; the invoking workflow defines its own steps, roles, report paths, and completion rules.

## Code line length

When writing or reviewing code in any stack, keep new and changed lines to **120 characters** or fewer, including indentation. Wrap long argument lists, calls and expressions at natural breaks. UI rendering and styles, email templates, PDF generation and similar layout code may exceed the limit. The limit still applies to application logic in the same files.

## Resolve skill files

Canonical paths below are relative to the library root containing this `catalog.md`. In the skills repository that root is `skills/`, with each skill under `<group>/<name>/SKILL.md`. Installed, every skill has a single copy in a flat folder named after its id, `<group>-<name>`. Examples include `.ai/skills/laravel-rust-models/SKILL.md` and `.ai/skills/quality-review/SKILL.md` in a project, or the same folders under `~/.ai/skills/` for the user.

Every installation includes planning, knowledge, quality and Factory. `basic` installs only these shared tools. Each selected stack includes all its skills plus TypeScript. Account-wide stack installs include the entire `frontend` group. Project installs include it when the project's `package.json` lists a frontend dependency such as React, Inertia or Vite. The project's `AGENTS.md` and `CLAUDE.md` list the active skills.

Resolve a selected skill in this order:

1. The project's `.ai/skills/<group>-<name>/SKILL.md` (`.skills/` in a project that uses Laravel Boost, which manages `.ai/`), in the target worktree or, when the worktree doesn't carry it, the main checkout.
2. Supplied library roots in their stated order, such as `~/.ai/skills/`: the prefixed folder in a flat root, or the canonical path in a library checkout.

Read the actual file and record its absolute path. Conflicting copies at the same priority require an explicit selection. Library roots outside the target worktree are read-only inputs. Do not infer another checkout's location or load every skill. A skill that names another by its bare name means the one in its own group: "see `models`" in a Laravel Rust skill means `laravel-rust/models` and in a Laravel PHP skill `laravel-php/models`, and "see `review`" in a quality skill means `quality/review`.

Report a missing required skill through the invoking workflow's blocked/reporting contract, naming the skill and canonical path. Project guidance takes precedence over defaults; skill selection does not expand write ownership or authorize external effects.

## Group indexes

Each group below with an index has an `index.md` beside its skills: which roles read each skill and when, the project's own skills it pairs with, how its stack scaffolds, its setup recipes, and review notes. It sits at `<group>/index.md` under the library root, both here and installed (`.ai/skills/laravel-rust/index.md`, or `.skills/laravel-php/index.md` beside Laravel Boost), and is resolved like a skill. A stack index's `Applies to:` line says which projects it's for.

| Group | Index |
|---|---|
| Laravel Rust | `laravel-rust/index.md` |
| Laravel Go | `laravel-go/index.md` |
| Laravel PHP | `laravel-php/index.md` |
| Nest | `nest/index.md` |
| TypeScript | `typescript/index.md` |
| Frontend | `frontend/index.md` |
| Quality | `quality/index.md` |

## Skill ids

A skill id is the folder path `<group>/<name>` under the library root. For example, `frontend/table-design` installs as `frontend-table-design`.

## Laravel Rust

| Skill id | Canonical path | Use when |
|---|---|---|
| laravel-rust/actions | `laravel-rust/actions/SKILL.md` | Creating, refactoring, or reviewing a Laravel Rust action function that makes a business decision and runs its queries and writes. |
| laravel-rust/architecture | `laravel-rust/architecture/SKILL.md` | Placing new Laravel Rust behaviour, starting a feature with domain-driver, naming modules and types, or reviewing where authorization, validation, queries, and responses belong. |
| laravel-rust/clippy | `laravel-rust/clippy/SKILL.md` | Running, configuring, or fixing rustfmt, Clippy, or the frontend lint and type checks in a Laravel Rust app, or adding stricter lints. |
| laravel-rust/frontend | `laravel-rust/frontend/SKILL.md` | Adding or changing Inertia React pages in a Laravel Rust app: page location, prop types, links and URLs, forms, pagination, select options, flash messages, or shared components. |
| laravel-rust/handlers | `laravel-rust/handlers/SKILL.md` | Adding or changing Laravel Rust handlers or routes, building login, register or logout, wiring an input struct and action to an endpoint, or choosing between an Inertia page, a redirect, and a JSON response. |
| laravel-rust/jobs | `laravel-rust/jobs/SKILL.md` | Adding or reviewing Laravel Rust queued jobs, events and listeners, queued mail or notifications, or other background work, or speeding up a request that does work the user doesn't wait for. |
| laravel-rust/migrations | `laravel-rust/migrations/SKILL.md` | Adding or changing a Laravel Rust migration, table, column, index, foreign key or backfill, or changing a table that already holds data. |
| laravel-rust/models | `laravel-rust/models/SKILL.md` | Creating or changing a Laravel Rust model, its owner, relationships, scopes or factory, the hooks that title-case names and capitalise titles and free text, a value enum with its labels and select options, or fixing an N+1 query. |
| laravel-rust/policies | `laravel-rust/policies/SKILL.md` | Writing or changing a Laravel Rust policy, choosing 403 or 404, letting guests or administrators through, or wiring a policy check into a handler, input struct or page. |
| laravel-rust/security | `laravel-rust/security/SKILL.md` | Reviewing a Laravel Rust change for security or preparing a deploy: privileged fields, secrets, raw SQL, sessions, CSRF and webhooks, CORS, tokens, rate limits, uploads, proxies, and production configuration. |
| laravel-rust/tests | `laravel-rust/tests/SKILL.md` | Writing, choosing, or running Laravel Rust tests: the owner, other-user and guest access matrix, validation errors, Inertia props, database state, or direct tests of shared actions. |
| laravel-rust/validation | `laravel-rust/validation/SKILL.md` | Adding or changing a `#[laravel::input]` or `#[laravel::query]` struct, its rules, who may submit it, or filters, sorting, and pagination. |

## Laravel Go

For apps using `go.laravel.com`. Pair these skills with the starter's `.agents/skills/` and the installed module's guides. See `laravel-go/architecture` for the domain layout and `laravel-go/validation` for the input file each operation owns.

| Skill id | Canonical path | Use when |
|---|---|---|
| laravel-go/actions | `laravel-go/actions/SKILL.md` | Creating or reviewing a Laravel Go domain action that loads records, applies a business rule, writes data, manages a transaction or returns a projection. |
| laravel-go/architecture | `laravel-go/architecture/SKILL.md` | Starting a Laravel Go feature, organizing packages by domain, sharing an operation, or deciding where handlers, validation, policies and queries belong. |
| laravel-go/frontend | `laravel-go/frontend/SKILL.md` | Building Laravel Go Inertia React pages, typed props, links, forms, flash messages, pagination or shared frontend components. |
| laravel-go/handlers | `laravel-go/handlers/SKILL.md` | Adding Laravel Go routes, resource handlers, route binding, middleware, login or registration, or returning an Inertia page, redirect or JSON response. |
| laravel-go/jobs | `laravel-go/jobs/SKILL.md` | Adding Laravel Go queued jobs, retryable side effects, events, listeners, scheduled tasks or durable workflows. |
| laravel-go/migrations | `laravel-go/migrations/SKILL.md` | Creating or registering a Laravel Go migration, changing schema, keys or indexes, or planning a backfill on existing data. |
| laravel-go/models | `laravel-go/models/SKILL.md` | Defining Laravel Go models, ownership, columns, relationships, scopes, factories or value enums, or addressing repeated queries and unintended serialization. |
| laravel-go/policies | `laravel-go/policies/SKILL.md` | Writing a Laravel Go ability, authorizing a bound resource, choosing 403 or 404, or exposing permission flags to Inertia. |
| laravel-go/security | `laravel-go/security/SKILL.md` | Reviewing Laravel Go authorization, input and data exposure, passwords, sessions, tokens, webhooks, uploads or deployment settings. |
| laravel-go/tests | `laravel-go/tests/SKILL.md` | Choosing, writing or running Laravel Go tests for HTTP behaviour, access control, validation, Inertia props, persistence, actions or background work. |
| laravel-go/tooling | `laravel-go/tooling/SKILL.md` | Running or fixing gofmt, go vet, Go tests, build checks, frontend checks or CI for a Laravel Go application. |
| laravel-go/validation | `laravel-go/validation/SKILL.md` | Adding or reviewing Laravel Go request bodies, filters, query parameters, typed input, validation rules, normalization, files or PATCH semantics. |

## Laravel PHP

Laravel 13 conventions, including React and Inertia inside a Laravel app (`laravel-php/frontend`). Each skill lists the paths it applies to. Business operations use `laravel-php/actions`; scaffolding uses Artisan, never domain-driver.

| Skill id | Canonical path | Use when |
|---|---|---|
| laravel-php/actions | `laravel-php/actions/SKILL.md` | Creating, refactoring, or reviewing a Laravel business operation that coordinates reads and writes through repositories. |
| laravel-php/api-responses | `laravel-php/api-responses/SKILL.md` | Adding or changing a Laravel JSON API endpoint, its response envelope or pagination output, or how API errors such as 401, 403, 404, 422, 429, and 500 are rendered. |
| laravel-php/architecture | `laravel-php/architecture/SKILL.md` | Placing new Laravel behaviour, naming a new class, planning a feature or refactor, or reviewing where queries, validation, authorization, and responses belong. |
| laravel-php/controllers | `laravel-php/controllers/SKILL.md` | Adding or changing Laravel controllers or routes, wiring a FormRequest and action to an endpoint, or choosing between an API response, Inertia page, and redirect. |
| laravel-php/data | `laravel-php/data/SKILL.md` | Creating or changing Laravel input Data classes and how their fields are normalised, output Resources, or the frontend-facing representation of a model, including partial updates. |
| laravel-php/eloquent-strictness | `laravel-php/eloquent-strictness/SKILL.md` | Enabling Eloquent strict mode, or when fixing a lazy-loading, missing-attribute, or discarded-attribute violation or an N+1 query. |
| laravel-php/enums | `laravel-php/enums/SKILL.md` | Adding or changing a PHP enum used by a Laravel model, or its stored values, labels, validation, or select options. |
| laravel-php/frontend | `laravel-php/frontend/SKILL.md` | Adding or changing React or Inertia pages, page props, Wayfinder routes, forms, or shared UI in a Laravel application's resources/js. |
| laravel-php/jobs | `laravel-php/jobs/SKILL.md` | Adding or reviewing Laravel queued jobs, listeners, or background work such as exports, reports, webhooks, imports, and notifications, or when a request is slow because it does work the user doesn't need to wait for. |
| laravel-php/migrations | `laravel-php/migrations/SKILL.md` | Adding or changing a Laravel migration, table, column, index, foreign key, or schema backfill. |
| laravel-php/models | `laravel-php/models/SKILL.md` | Creating or changing an Eloquent model, or its casts, relationships, scopes, fillable columns, or PHPDoc properties. |
| laravel-php/phpstan | `laravel-php/phpstan/SKILL.md` | Adding or running PHPStan or Larastan in a Laravel application, or when PHPStan reports an error. |
| laravel-php/requests | `laravel-php/requests/SKILL.md` | Adding or changing a Laravel FormRequest, validation rules, request authorization, or query parameters such as filters, sorting, and pagination. |
| laravel-php/repositories | `laravel-php/repositories/SKILL.md` | Adding or changing application database queries, writes, relation loads, list search and filters, locks and transactions, or moving persistence out of an action or service. |
| laravel-php/security | `laravel-php/security/SKILL.md` | Adding or reviewing Laravel authorization, policies, authentication, API tokens, CORS, CSRF exceptions, file uploads, raw queries, HTML output, rate limits, or production configuration, or before deploying a Laravel application. |
| laravel-php/tests | `laravel-php/tests/SKILL.md` | Writing, choosing, or running tests for a Laravel application, including Pest unit, feature, action, HTTP, and browser tests, or deciding which tests a change needs. |

## Nest

NestJS conventions for Drizzle and Zod, with the per-action file layout domain-driver generates. A project already on Prisma keeps it; each persistence skill ends with its Prisma equivalents. Business operations use `nest/actions`.

| Skill id | Canonical path | Use when |
|---|---|---|
| nest/actions | `nest/actions/SKILL.md` | Creating or reviewing a NestJS class that runs one business operation: its typed input, actor, transaction, side effects, and return value. |
| nest/api-responses | `nest/api-responses/SKILL.md` | Adding or changing a NestJS route's Swagger docs, or the response envelope, exception filter, error codes, or paginated output, or how validation, auth, database, and unexpected errors reach the client. |
| nest/architecture | `nest/architecture/SKILL.md` | Adding a NestJS feature or module, deciding where code belongs, sharing providers, fixing dependency-resolution or circular-import errors, using events, or setting up config validation, logging, and shutdown. |
| nest/controllers | `nest/controllers/SKILL.md` | Adding or changing a NestJS controller or route, wiring DTOs, pipes, and guards, choosing an HTTP method or status, or reading the actor. |
| nest/database | `nest/database/SKILL.md` | Setting up the Drizzle module, changing schema conventions, writing repository queries, fixing N+1 queries or over-fetching, using transactions, translating database errors, or paginating. |
| nest/dtos | `nest/dtos/SKILL.md` | Creating Zod request schemas and DTOs, query or path validation, or partial updates, or deciding what an endpoint returns and how a database row becomes it. |
| nest/jobs | `nest/jobs/SKILL.md` | Adding BullMQ background work or recurring jobs, or when a request is slow because of work the client needn't wait for. |
| nest/migrations | `nest/migrations/SKILL.md` | Changing tables, columns, or constraints with Drizzle Kit, writing backfills, or running migrations locally, in CI, or in production. |
| nest/security | `nest/security/SKILL.md` | Adding or reviewing auth and permission guards, public routes, ownership and tenant scoping, rate limits, CORS and helmet, JWT and refresh tokens, passwords, or secrets. |
| nest/tests | `nest/tests/SKILL.md` | Writing or running NestJS unit and e2e tests, using an isolated test database, overriding providers, or deciding which tests a change needs. |

## TypeScript

Language rules for TypeScript in any stack. A stack skill wins where it is more specific, such as `nest/dtos` for request schemas.

| Skill id | Canonical path | Use when |
|---|---|---|
| typescript/best-practices | `typescript/best-practices/SKILL.md` | Reading, writing, or reviewing any .ts or .tsx file: discriminated unions, branded ids, parsing external data at the boundary, removing `as` casts and `any`, exhaustive switches. |

## Frontend

| Skill id | Canonical path | Use when |
|---|---|---|
| frontend/button-design | `frontend/button-design/SKILL.md` | Designing or reviewing form and dialog buttons or buttons that trigger actions such as uploads and deletions. |
| frontend/destructive-actions | `frontend/destructive-actions/SKILL.md` | Adding or reviewing deletion, bulk removal or other irreversible actions in a web UI. |
| frontend/dialog-design | `frontend/dialog-design/SKILL.md` | Choosing between a dialog and a dedicated page or handling form submission inside a dialog. |
| frontend/empty-states | `frontend/empty-states/SKILL.md` | A list, table or search can return no records or no matches. |
| frontend/form-design | `frontend/form-design/SKILL.md` | Laying out web forms or handling values and focus after a failed submission. |
| frontend/input-design | `frontend/input-design/SKILL.md` | Designing, building or reviewing web form fields and their validation feedback. |
| frontend/loading-states | `frontend/loading-states/SKILL.md` | Displaying a page, list or component during initial loading or background refresh. |
| frontend/mobile-design | `frontend/mobile-design/SKILL.md` | Building or reviewing responsive web layouts, controls and tables on narrow screens. |
| frontend/notifications | `frontend/notifications/SKILL.md` | Communicating successful actions, validation errors or request failures in a web UI. |
| frontend/page-layout | `frontend/page-layout/SKILL.md` | Creating or reviewing page headings, content widths, spacing and visual grouping in a web UI. |
| frontend/search-filters | `frontend/search-filters/SKILL.md` | Adding or changing search, filters or their interaction with pagination and URL state. |
| frontend/select-design | `frontend/select-design/SKILL.md` | Designing or reviewing select fields, searchable dropdowns and the values they submit. |
| frontend/table-design | `frontend/table-design/SKILL.md` | Designing, building or reviewing a data table in a web UI, including its layout, row actions, toolbar or pagination. |

## Planning

Interactive skills that need the person in the conversation. Never assign them to unattended job agents.

| Skill id | Canonical path | Use when |
|---|---|---|
| planning/brainstorming | `planning/brainstorming/SKILL.md` | Brainstorming an idea, feature or design, or asking to be grilled: explore intent and approaches, settle decisions one question at a time with a recommendation, and write an agreed design. Runs outside Factory. Skip fully specified, authorized changes. |

## Knowledge

| Skill id | Canonical path | Use when |
|---|---|---|
| knowledge/learning | `knowledge/learning/SKILL.md` | Finding relevant prior lessons or recording reusable reasoning from explicitly verified fixes or dismissed findings in a grouped project knowledge index. The factory uses it when installed. |

## Quality

The review agents use these on every job, whatever the stack: `review`, `thermo-nuclear-review`, `deslop` and `simplicity` for code review, and `security-review` for security review. Where one overlaps a stack skill, the stack skill decides placement, layering and how the framework enforces a control, and its rules count as project guidance; the quality skill decides what counts as a finding, how it's proven, and how severe it is.

| Skill id | Canonical path | Use when |
|---|---|---|
| quality/deslop | `quality/deslop/SKILL.md` | Reviewing a branch for AI-generated slop: narrating comments, defensive checks and swallowed errors on trusted paths, lint suppressions and casts, needless nesting, leftover debug output, and style drift from the surrounding code. |
| quality/review | `quality/review/SKILL.md` | Reviewing a diff, branch, or pull request and deciding what blocks the merge: real bugs versus pre-existing problems, taste, and claims about code outside the diff. |
| quality/security-review | `quality/security-review/SKILL.md` | Reviewing a change for security: tracing each entry point to an attack path across a boundary, deciding what blocks, and rating severity, with attack-class checklists per surface. |
| quality/simplicity | `quality/simplicity/SKILL.md` | Reviewing a change for complexity it didn't need: nested conditionals, pass-through functions, unused options and generality, checks the types rule out, and stale comments. |
| quality/thermo-nuclear-review | `quality/thermo-nuclear-review/SKILL.md` | Reviewing a change against a strict maintainability bar: structural regressions, missed restructurings that would make it much simpler, spaghetti branching, wrong-layer logic, file size, and type contracts. |
