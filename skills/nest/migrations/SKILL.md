---
name: migrations
description: Use when adding or changing a table, column, index, relation, or constraint in a NestJS app, writing a backfill, or running migrations locally, in CI, or in production. Drizzle Kit by default; a project already on Prisma keeps Prisma Migrate.
---

# Migrations

Applies to: `src/database/schema/**`, `drizzle/**`, `drizzle.config.ts`. Project guidance and existing conventions win over these defaults.

## Rules

- Run the project's installed `drizzle-kit` (`npm exec`, `pnpm exec`, or its own script), never a download-latest form such as `npx -y`. Its major version decides the folder layout below; check it with `npm ls drizzle-kit`.
- Change the table in `src/database/schema/` first, following the conventions in `database`. Then generate the migration with the project's script, such as `pnpm db:generate --name add_project_archived_at`, or `drizzle-kit generate --name add_project_archived_at`.
- Commit the schema change and everything `generate` wrote together:
  - **drizzle-kit 1.0** (with `drizzle-orm` 1.0, as `@nestjs/drizzle` uses): one folder per migration, `drizzle/<UTC timestamp>_<name>/`, holding `migration.sql` and `snapshot.json`. On Postgres the first snapshot holds the whole schema and every later one only its own changes, so keep every folder, the first above all.
  - **drizzle-kit 0.x:** `drizzle/<index>_<name>.sql`, plus the `drizzle/meta/` journal and snapshot.

  Never edit a snapshot or the `meta/` files by hand. When a command says the folder is outdated (`migrations_outdated_error`, or "please run drizzle-kit up"), run `drizzle-kit up` once, which moves a 0.x folder to the 1.0 layout without changing any SQL, and commit that on its own.
- Read the generated SQL before committing.
- A diff that could be a rename or a drop and create stops `generate`: drizzle-kit prompts in a terminal, and otherwise exits 2 with the open decisions (`status: "missing_hints"` with `--output json`). Don't guess at either: avoid renames in feature work (see **Expand and contract**), and when one is required, ask the person who owns the schema, then pass their answer as `--hints`.
- Backfills and SQL the schema can't express go in an empty migration made with `drizzle-kit generate --custom --name backfill_project_slugs`, which you then fill in. drizzle-kit never reads a custom migration's SQL, so `check` can't see what it changes.
- Never edit a migration that has run outside your machine; add a new one.
- `drizzle-kit push` is for throwaway prototypes only. A project with a `drizzle/` folder always generates and applies migrations.
- CI and production apply pending migrations with `drizzle-kit migrate`, or `migrate()` from `drizzle-orm/node-postgres/migrator`, as a deploy step before the new version starts, not at application boot on every replica. Drizzle records applied migrations in `drizzle.__drizzle_migrations`.

## Expand and contract

A rename, a type change, or a new required column spans separate deploys, because the old version keeps running while the new one rolls out:

1. Expand: add the new column or table, nullable or with a default.
2. Backfill it, and have the code write both shapes.
3. Switch reads to the new shape.
4. Contract: make it required, and drop the old column in a later migration.

Never add a required column without a default to a table that has rows, or drop a column the running version still reads.

## Verify

- `drizzle-kit check` reports no inconsistent or colliding migrations. With 1.0, migrations from two git branches that don't conflict get a merge migration from the next `generate`; conflicting ones stop `check`, `generate` and `migrate` (see the official `drizzle` skill).
- The e2e suite runs against a test database built from the real migrations (see `tests`).

## Prisma projects

Change `prisma/schema.prisma`, then run `npx prisma migrate dev --name add_project_archived_at` against your local database and `npx prisma generate` afterwards, because since Prisma 7 `migrate dev` no longer regenerates the client. Commit the schema with `prisma/migrations/<timestamp>_<name>/migration.sql`. Use `--create-only` when the SQL needs editing: a renamed field generates a drop and an add, which loses data, so edit it into `RENAME COLUMN` or keep the column and rename only the field with `@map`. `migrate dev`, `migrate reset`, and `db push` are for local databases; CI and production run `npx prisma migrate deploy`, and `npx prisma migrate status` shows nothing pending.

Adapted in part from [nestjs-best-practices](https://github.com/IsaacHatilima/agent-nestjs-skills/tree/main/skills/nestjs-best-practices) (MIT).
