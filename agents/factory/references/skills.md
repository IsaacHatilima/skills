# Factory skill selection

The [shared catalog](../../../skills/catalog.md) defines reusable skills and their canonical paths. An installed factory reads the catalog named by `skills.catalog` in the project's `factory/config.json`, usually `.ai/skills/catalog.md` in the project or `~/.ai/skills/catalog.md` for the user; it must not assume that this source checkout exists. Every agent's prompt header names the catalog, this file, and the library roots.

Spec-writer discovers the project, selects task-relevant skills from that catalog, and records `Skill | Package or scope | Roles | Resolved path | Why` under `## Skills` in `spec.md`, with `Status: READY` or `Status: BLOCKED`. Intake reads no skills: it judges the request against the project, not its conventions. Interactive planning skills run outside Factory: never assign them to job agents. An agreed design explicitly supplied with the request is input to the job, not a reason to restart discovery with the user.

Every role reads its assigned files. The factory's scripts refuse to start a stage while a selected file can't be read, and a BLOCKED spec goes to a person before anything is built. Select only skills the installed catalog or the project actually has: a skill named here that isn't installed is neither selected nor a reason to block. Discovery, verification, security checks, UX/UI review, and documentation have baseline instructions in the factory roles.

## Group indexes

Each skill group has an index beside its skills, at `<group>/index.md` under the library root that holds the catalog: the folder of the catalog the header names. An index says which projects it applies to, which roles read each of its skills and when, how its skills pair with the project's own skills and which wins, how features are scaffolded, and the setup recipes the factory needs. Follow it; this file holds no stack knowledge.

- For a Laravel Rust app, read `laravel-rust/index.md`.
- For a Laravel Go app (`go.laravel.com` in `go.mod`), read `laravel-go/index.md`.
- For a Laravel PHP app, read `laravel-php/index.md`.
- For a Nest app (`@nestjs/core` in `package.json`), read `nest/index.md`.
- For any TypeScript change, also read `typescript/index.md`. It adds to the stack's index and never replaces it.
- For web UI changes, also read `frontend/index.md` when installed.
- For every job, read `quality/index.md`.

Read every installed index whose `Applies to:` line matches a package the task touches, and select its skills by their `When` column for the roles in their `Roles` column. A skill marked `Required` goes in every spec, for those roles: the factory refuses a READY spec without it, and one that isn't installed makes the spec BLOCKED, like any missing skill.

## Project learning

Every installation includes the learning skill. For older installations, select it when available.

| Skill id | Assign to | Condition |
|---|---|---|
| `knowledge/learning` | spec-writer, builder, every reviewer, teacher | Every job retrieves applicable project lessons, and the teacher records the confirmed resolution batch. Without it, the job header says no learning skill is installed: agents skip lessons and the factory skips the teacher. |

The project knowledge root defaults to `Knowledge/`; `factory/config.json` can set `knowledge.root` to a safe repository-relative folder. Teacher writes knowledge; documenter writes feature docs only. An absent collection does not block a job.

## Other stacks

A stack with no installed index or catalog entry uses project guidance and any explicitly supplied project skill, recorded as that choice. If the task needs a framework's skills and the project names a catalog entry for it that isn't installed, report its canonical path and block. Do not substitute another stack's skills.

Resolve paths using the installed catalog's precedence rules and record absolute readable paths. Library roots are read-only during a feature job. Skill selection does not change write ownership or approval policy.
