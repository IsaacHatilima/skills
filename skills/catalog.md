# Skill catalog

Any workflow can select skills from this library. Selection depends on its task and required capabilities; the invoking workflow defines its own steps, roles, report paths, and completion rules.

## Resolve skill files

Canonical paths below are relative to the library root containing this `catalog.md`. In the skills repository that root is `skills/`, with skills under `laravel-rust/<name>/SKILL.md`, `planning/<name>/SKILL.md`, `knowledge/<name>/SKILL.md` and `quality/<name>/SKILL.md`. Installed, every skill has a single copy in a flat folder named after its id, `<group>-<name>`: `.ai/skills/laravel-rust-models/SKILL.md` or `.ai/skills/quality-review/SKILL.md` in a project, or under `~/.ai/skills/` for the user. Laravel Rust, planning and knowledge skills are installed when picked; the quality skills come with any Laravel Rust skill or the factory. The project's `AGENTS.md` and `CLAUDE.md` point agents there.

Resolve a selected skill in this order:

1. The project's `.ai/skills/<group>-<name>/SKILL.md`, in the target worktree or, when the worktree doesn't carry it, the main checkout.
2. Supplied library roots in their stated order, such as `~/.ai/skills/`: the prefixed folder in a flat root, or the canonical path in a library checkout.

Read the actual file and record its absolute path. Conflicting copies at the same priority require an explicit selection. Library roots outside the target worktree are read-only inputs. Do not infer another checkout's location or load every skill. A skill that names another by its bare name means the one in its own group: "see `models`" in a Laravel Rust skill means `laravel-rust/models`, and "see `review`" in a quality skill means `quality/review`.

Report a missing required skill through the invoking workflow's blocked/reporting contract, naming the skill and canonical path. Project guidance takes precedence over defaults; skill selection does not expand write ownership or authorize external effects.

## Skill ids

A skill id is `<group>/<name>`, its folder path under the library root: `laravel-rust/<name>`, `planning/<name>`, `knowledge/<name>` or `quality/<name>`. Installed, it becomes `<group>-<name>`.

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
| laravel-rust/models | `laravel-rust/models/SKILL.md` | Creating or changing a Laravel Rust model, its owner, relationships, scopes or factory, a value enum with its labels and select options, or fixing an N+1 query. |
| laravel-rust/policies | `laravel-rust/policies/SKILL.md` | Writing or changing a Laravel Rust policy, choosing 403 or 404, letting guests or administrators through, or wiring a policy check into a handler, input struct or page. |
| laravel-rust/security | `laravel-rust/security/SKILL.md` | Reviewing a Laravel Rust change for security or preparing a deploy: privileged fields, secrets, raw SQL, sessions, CSRF and webhooks, CORS, tokens, rate limits, uploads, proxies, and production configuration. |
| laravel-rust/tests | `laravel-rust/tests/SKILL.md` | Writing, choosing, or running Laravel Rust tests: the owner, other-user and guest access matrix, validation errors, Inertia props, database state, or direct tests of shared actions. |
| laravel-rust/validation | `laravel-rust/validation/SKILL.md` | Adding or changing a `#[laravel::input]` or `#[laravel::query]` struct, its rules, who may submit it, or filters, sorting, and pagination. |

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
