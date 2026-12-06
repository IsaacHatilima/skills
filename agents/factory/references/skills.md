# Factory skill selection

The [shared catalog](../../../skills/catalog.md) defines reusable skills and their canonical paths. An installed factory reads the catalog named by `skills.catalog` in the project's `factory/config.json`, usually `.ai/skills/catalog.md` in the project or `~/.ai/skills/catalog.md` for the user; it must not assume that this source checkout exists. Every agent's prompt header names the catalog, this file, and the library roots.

Spec-writer discovers the project, selects task-relevant skills from that catalog, and records `Skill | Package or scope | Roles | Resolved path | Why` under `## Skills` in `spec.md`, with `Status: READY` or `Status: BLOCKED`. Intake reads no skills: it judges the request against the project, not its conventions. Interactive planning skills run outside Factory: never assign them to job agents. An agreed design explicitly supplied with the request is input to the job, not a reason to restart discovery with the user.

Every role reads its assigned files. The factory's scripts refuse to start a stage while a selected file can't be read, and a BLOCKED spec goes to a person before anything is built. Select only skills the installed catalog or the project actually has: a skill named here that isn't installed is neither selected nor a reason to block. Discovery, verification, security checks, UX/UI review, and documentation have baseline instructions in the factory roles.

## Laravel Rust

A Laravel Rust app is a package whose `Cargo.toml` depends on the `laravel-rust` crate. Select by the code actually changed, and choose the skills whose documented scope matches the task, not every skill.

| Skill id | Assign to | Condition |
|---|---|---|
| `laravel-rust/architecture` | spec-writer, builder, reviewer-code | Any change to the app: where behaviour goes, feature folders, and scaffolding a feature with domain-driver. |
| `laravel-rust/handlers` | spec-writer, builder, reviewer-code, reviewer-security | Handlers or routes change, including route groups and middleware such as Authenticate, RedirectIfAuthenticated and Throttle, and login and register. |
| `laravel-rust/validation` | spec-writer, builder, reviewer-code, reviewer-security | An input or query struct, its rules, or who may submit it changes. |
| `laravel-rust/actions` | spec-writer, builder, reviewer-code | An action changes. |
| `laravel-rust/models` | spec-writer, builder, reviewer-code | A model, its owner, relationships, scopes, factory or value enums change. |
| `laravel-rust/migrations` | spec-writer, builder, reviewer-code | A migration, table, column, index or foreign key changes, including a generated one the feature keeps or deletes. |
| `laravel-rust/policies` | spec-writer, builder, reviewer-code, reviewer-security | A policy or authorization check changes, including a generated policy kept or deleted. |
| `laravel-rust/frontend` | spec-writer, builder, reviewer-code, reviewer-ux, reviewer-ui | Inertia React pages, props, forms, links, pagination or flash messages change. |
| `laravel-rust/jobs` | spec-writer, builder, reviewer-code | Queued jobs, events, listeners, or queued mail or notifications change. |
| `laravel-rust/tests` | spec-writer, builder, reviewer-code | Any behaviour change: the test layers and the owner, other-user and guest access matrix the criteria name. |
| `laravel-rust/security` | builder, reviewer-security, approver | Authentication, sessions, passwords, tokens, privileged fields, raw SQL, uploads, webhooks or other trust boundaries change. Reviewer-security reads it for every reviewed change. |
| `laravel-rust/clippy` | builder, reviewer-code | Any Rust or frontend code changes: rustfmt, Clippy, and the frontend lint and type checks. |

Each `laravel-rust/*` skill names the official Laravel Rust skill it builds on, in the project's `.agents/skills/<name>/SKILL.md` (for example `auth-and-authorization`, `validation-and-input`, `database-and-models`, `inertia-frontend`, `queues-and-workflows`, `testing-laravel-rust-apps`, `writing-laravel-rust-apps`). Select the official skill alongside its `laravel-rust` skill, for the same roles, when the task is in its area, and record the main checkout's absolute path. Where the two differ, the `laravel-rust` skill says which one wins.

For example, register and login select `architecture`, `handlers`, `validation`, `actions`, `security`, `tests`, `frontend` and `clippy`, plus the official `auth-and-authorization` and `validation-and-input`.

### Scaffolding with domain-driver

A Laravel Rust app scaffolds each new feature folder with domain-driver's `make:feature`, run through the command the job header names (`Domain-driver command:`, from `scaffold.domain_driver` in `factory/config.json`), never an assumed bare `domain-driver`. `laravel-rust/architecture` and `laravel-rust/handlers` say what the generator writes and which generated files a feature keeps, rewrites or deletes; the spec turns that into explicit Keep, Delete and Then lists.

## Quality

The quality skills install with every stack and are the reviewers' standard, not the builder's: the builder keeps its own simplify pass and the stack's lint skill. Every spec assigns all five, whatever the stack; the factory refuses a READY spec without them, and one that isn't installed makes the spec BLOCKED, like a missing stack skill.

| Skill id | Assign to | Condition |
|---|---|---|
| `quality/simplicity` | reviewer-code | Application code changes: the smallest change that fully meets the spec. |
| `quality/deslop` | reviewer-code | Application code changes: slop the diff adds. |
| `quality/thermo-nuclear-review` | reviewer-code | Application code changes: the code reviewer's approval bar. |
| `quality/review` | reviewer-code | A code change is reviewed: what counts as evidence, and how to write a finding. |
| `quality/security-review` | reviewer-security | A code change is reviewed for security, alongside the stack's security skill such as `laravel-rust/security`. Read only the reference checklists for the surfaces the diff touches. |

## Optional capabilities

Select these only when the installed catalog has them.

| Skill id | Assign to | Condition |
|---|---|---|
| `knowledge/learning` | spec-writer, builder, every reviewer, teacher | Every job retrieves applicable project lessons, and the teacher records the confirmed resolution batch. Without it, the job header says no learning skill is installed: agents skip lessons and the factory skips the teacher. |

The project knowledge root defaults to `Knowledge/`; `factory/config.json` can set `knowledge.root` to a safe repository-relative folder. Teacher writes knowledge; documenter writes feature docs only. An absent collection does not block a job.

## Other stacks

A stack with no catalog entry uses project guidance and any explicitly supplied project skill, recorded as that choice. If the task needs a framework's skills and the project names a catalog entry for it that isn't installed, report its canonical path and block. Do not substitute another stack's skills.

Resolve paths using the installed catalog's precedence rules and record absolute readable paths. Library roots are read-only during a feature job. Skill selection does not change write ownership or approval policy.
