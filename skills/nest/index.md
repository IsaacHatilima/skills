# Nest

Applies to: a Node.js app whose `package.json` depends on `@nestjs/core`.

Select by the code actually changed, and choose the skills whose documented scope matches the task, not every skill. Any TypeScript change also selects `typescript/best-practices` when it's installed (see `typescript/index.md`).

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `nest/architecture` | spec-writer, builder, reviewer-code |  | Any change to the app: feature folders and modules, where behaviour goes, providers, events, config, logging and shutdown, and scaffolding with domain-driver. |
| `nest/controllers` | spec-writer, builder, reviewer-code, reviewer-security |  | A controller or route changes: its method, status, path order, DTOs, pipes, guards or the actor it reads. |
| `nest/dtos` | spec-writer, builder, reviewer-code, reviewer-security |  | A Zod request schema, DTO, query or path validation, partial update, output schema or mapper changes. |
| `nest/actions` | spec-writer, builder, reviewer-code |  | A service that runs one business operation changes. |
| `nest/database` | spec-writer, builder, reviewer-code |  | The database module, a schema table, a repository query or write, a transaction, error translation or pagination changes. |
| `nest/migrations` | spec-writer, builder, reviewer-code |  | A table, column, index, relation or constraint changes, or a backfill or migration run is needed. |
| `nest/api-responses` | spec-writer, builder, reviewer-code, reviewer-security |  | A route is added or changed (its Swagger docs), or the response envelope, interceptor, exception filter, error codes, paginated output or API docs setup changes, or a new error reaches the client. |
| `nest/jobs` | spec-writer, builder, reviewer-code |  | BullMQ queues, processors, recurring jobs or other background work change. |
| `nest/tests` | spec-writer, builder, reviewer-code |  | Any behaviour change: which unit and e2e tests it needs, provider overrides and the isolated test database. |
| `nest/security` | builder, reviewer-security, approver |  | Authentication or permission guards, public routes, ownership and tenant scoping, rate limits, CORS and helmet, tokens, passwords or secrets change. Reviewer-security reads it for every reviewed change. |

## Project skills

The official NestJS skills (`nestjs`, `nestjs-feature`, `nestjs-auth`, `nestjs-data`, `nestjs-testing`, `nestjs-production`, from `npx @nestjs/skills add`) live in the project's `.agents/skills/<name>/SKILL.md` or `.claude/skills/<name>/SKILL.md` when the project has them. Select the matching one alongside its `nest` skill, for the same roles, when the task is in its area, and record the main checkout's absolute path:

| Official skill | Alongside |
|---|---|
| `nestjs` | `architecture` |
| `nestjs-feature` | `architecture`, `controllers`, `dtos`, `api-responses` |
| `nestjs-auth` | `security` and `controllers`, for sign-in, sessions, tokens, API keys and permissions |
| `nestjs-data` | `database`, `migrations` |
| `nestjs-testing` | `tests` |
| `nestjs-production` | `architecture`, `security` and `jobs`, for config, logging, health checks, rate limits, shutdown and queues; `api-responses`, for the Swagger setup |
| `drizzle` (Drizzle's own, from the project's `drizzle-kit skills`) | `database` and `migrations`, for drizzle-kit commands, the migrations folder, rename hints and branch conflicts |

Where an official skill and a `nest` skill differ, the `nest` skill wins: it records the project's layout (one class per action in each layer, as domain-driver generates), actions over repositories, and the `{ success, data, error }` envelope, which the official skills' general advice doesn't know. The official skills win on what the `nest` skills don't cover, such as Server-Sent Events, observability and health checks. Project guidance (`AGENTS.md`, `CLAUDE.md`) wins over both.

## Scaffolding

A Nest app scaffolds each new feature with `domain-driver`. Run it through the header's `Tools:` command for it, if the header gives one, never an assumed bare `domain-driver` or `npx domain-driver` otherwise. `nest/architecture` says where the generated folders go, and `nest/controllers`, `nest/dtos` and `nest/actions` say what to change in the generated files.

- **Spec:** confirm `cd <worktree> && domain-driver detect` prints `Stack: nest` (it also prints the feature root: `--root`, then `domainDriver.featureRoot` in `package.json`, then `src/features` if it exists, then `src`). Then write each command with its flags. Global flags go before the command: `--root <dir>`, and `--no-auto-register` to print module registrations instead of editing the module files.
  - `make:feature notes/Note -a` writes, under `<root>/notes/`:
    - `notes.module.ts`, registered in the area module or `src/app.module.ts`;
    - `controllers/`, `services/` and `repositories/`, each with `ListNote`, `ShowNote`, `CreateNote`, `UpdateNote` and `DeleteNote` files, such as `controllers/CreateNote.controller.ts`, all registered in the module;
    - `dto/CreateNote.dto.ts` and `dto/UpdateNote.dto.ts` (`createZodDto`);
    - `schemas/Note.schema.ts`, `schemas/CreateNote.schema.ts` and `schemas/UpdateNote.schema.ts`;
    - `types/Note.types.ts`.

    Without `-a` it writes only the six folders, each with a `.gitkeep`, and the module.
  - `make:action notes/Note archiveNote` adds one bespoke action: `controllers/ArchiveNote.controller.ts`, `services/ArchiveNote.service.ts` and `repositories/ArchiveNote.repository.ts`, registered before `ShowNoteController` so its route isn't swallowed by `:id`. Its flags are `--with-input` (adds `schemas/ArchiveNote.schema.ts` and `dto/ArchiveNote.dto.ts`, validating the body, or the query with `--method get`), `--returns list|one|void` (default `list`), `--method get|post|put|patch|delete` (default `post` with `--with-input`, otherwise `get`), and `--on-record` for a `/:id/<slug>` route. Name the action verb then noun, as `nest/actions` says: the file and class names and the route slug come from it, so `archiveNote --on-record` routes `GET :id/archive-note`, and the spec names the route path when it should differ. Editing an existing module needs the project's own `typescript` package; when the command prints `Did not edit … Add by hand`, add the printed imports and registrations in that order.
  - An entity named like a `@nestjs/common` export, such as `Post` or `Get`, keeps its name: the generated file imports the decorator as `Nest<Name>` (`Post as NestPost`, used as `@NestPost()`). Don't rename the entity to avoid it.
  - `make:controller`, `make:service`, `make:repository`, `make:schema` and `make:types <feature>/<Entity>` write one layer of the standard actions for an existing feature.
  - There is no generator for migrations, jobs or tests, and none adds the response envelope or Drizzle code: write them by hand as `nest/migrations`, `nest/jobs`, `nest/tests`, `nest/api-responses` and `nest/database` say. `--route` changes nothing on Nest.

  Turn the output into explicit Keep, Delete and Then lists that name every file:
  - **Then:** every generated repository is a stub that throws, to be written with Drizzle as `nest/database` says; the generated `schemas/<Entity>.schema.ts` response schema gets the real fields and the input schemas become `z.strictObject()` (see `nest/dtos`); and every generated controller needs the changes `nest/controllers` lists (`@Put` to `@Patch` for a partial update, no `@HttpCode(204)` on Delete, a pipe on `@Param('id')`, and `@Post` or `@Patch` for a `make:action` that changes state, which generates `@Get` without `--with-input`).
  - **Delete:** the standard actions the feature doesn't route, with their module entries.
- **Builder:** run `domain-driver` from the app root in the worktree. If it prints a `Stack:` that differs from the spec, stop and write BLOCKED.

## Factory setup

- **Tests and the development database.** The e2e suite truncates every table, so it must never run against the development database in `.env`. Point the checks at the job's own database by exporting `DATABASE_URL="<server URL>/${FACTORY_JOB_DATABASE:-factory_checks}"`, and confirm that the project's test setup reads it: a dotenv call with `override: true`, or a Vitest `test.env` or `.env.test` that sets the URL, wins over the exported variable and has to be changed to read it. Database suites run serially (see `nest/tests`).
- **Job database.** Create `<job database>` with the server's client, then apply the migrations with `DATABASE_URL=<server URL>/<job database>` and the project's migrate script (or `npx drizzle-kit migrate`; `npx prisma migrate deploy` on Prisma), and start the app with the same `DATABASE_URL` and `PORT=<port>`. Exported variables win over `.env` with `@nestjs/config` and dotenv's defaults.
- **Local proxy.** When the app sits behind a local HTTPS proxy such as Caddy, the app must trust it: `app.set('trust proxy', 'loopback')` on Express, in the shared HTTP setup function (see `nest/security`). Trust only the proxy's addresses, never every hop.

## Review notes

- **Layout.** domain-driver lays a feature out as `controllers/`, `services/`, `repositories/`, `schemas/`, `dto/` and `types/`, one file per action in each. Its one-class-per-action layers are the architecture, even where the official skills put a feature in one controller and one service: never ask to collapse them; judge what each file holds.
- **Scaffold.** Any generated file the feature doesn't use is a finding, such as an unrouted standard action, an empty repository, or an unused schema or DTO.
- **API docs.** Every app serves Swagger at `/docs` outside production. A route without `@ApiEnvelope()` for its success and failure statuses, a hand-written `@ApiBody`, `@ApiProperty` or envelope that repeats a schema, Swagger decorators with no `SwaggerModule.setup()` serving them, or a feature with no test that `/docs-json` lists its routes is a finding (see `nest/api-responses`).
- **Access control.** The enforcement points are the global authentication guard and its `@Public()` opt-out, the permission guards and decorators on the controller, and the owner or tenant id the action passes to every repository query (see `nest/security`). A Node service without Nest enforces the same in its middleware and route handlers: a route registered outside the authenticated router is a finding.
