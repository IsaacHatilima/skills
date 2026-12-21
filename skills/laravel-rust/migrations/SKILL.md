---
name: migrations
description: "Use when adding or changing a Laravel Rust migration, table, column, index, foreign key, or data backfill, or when a schema change has to reach a database that already holds data."
---

# Migrations

Applies to: `database/migrations/**`.

This builds on the official `database-and-models` skill. Read `migrations.md` and `schema.md` in the installed docs for every column type, modifier and index option.

## Forward-only

Laravel Rust migrations have no `down` function and no rollback command. Each file defines one `migrate` function, and Laravel tracks it by file name.

- Once a migration has run anywhere shared (a teammate's database, staging or production), never edit or rename it. An edited migration doesn't run again, and a renamed one runs a second time. Change the table with a new migration instead.
- Before the first deploy, or before a new migration has left your machine, you may edit it and rebuild your local database with `laravel migrate:fresh`. Say in the change that a fresh migrate is needed.
- To undo a change, write a migration that reverses it, such as one that drops the column added earlier. Dropping a column or table deletes its data, so say so in the change.

## Files

- Create a migration with `laravel make:migration <name>` or the project’s equivalent. File names start with the UTC time, so they run in creation order. Names say what they do: `create_blogs_table`, `add_title_to_blogs_table`, `drop_published_at_from_posts_table`.
- Keep every file directly in `database/migrations/`. The `migrations!` macro in `src/app.rs` doesn't read subfolders, and `build.rs` makes Cargo rebuild when files are added.
- Take `&mut Transaction<'_>`, so the migration and its record roll back together if it fails. Take `&Connection` only for statements that can't run in a transaction, such as an `.online()` index on PostgreSQL or a batched backfill. Write those to be safe to run again from the top (`IF EXISTS`).
- On MySQL and MariaDB, DDL commits implicitly, so give each table change its own file.
- Create framework tables with their macros (`laravel::session::table!()`, `laravel::queue::tables!()` and so on), not hand-written schemas.

## Tables and columns

- Table names are plural snake_case, matching what `#[model]` infers (`blogs` for `Blog`, `blog_posts` for `BlogPost`). A pivot table joins the two singular names alphabetically (`role_user`).
- Primary keys are `table.id()`, which the model reads as `u64`. Use `uuid` with a `laravel::str::Uuid` field only when the record's id must not be guessable or must be created outside the database. Don't convert an existing key without a planned migration of every referencing table.
- Every column the model declares exists with a matching type and nullability (see the table in `schema.md`). A `.nullable()` column is an `Option<T>` field, and a column with `.default(..)` is a `#[default]` field.
- Enum columns are `string` columns holding the Serde name (see `models`), with any default written as that literal (`.default("draft")`). Don't use `enumeration`, because adding a variant would then need a migration.
- Money is a `decimal(name, total, places)` column read as `laravel::numeric::Decimal`, never `float` or `double`.

## Foreign keys and the owner

- A foreign key matches the type of the key it references: `foreign_id` for an `id()` parent, `foreign_uuid` for a UUID parent.
- Every foreign key states what happens when its parent is deleted:
  - `cascade_on_delete()` only for records that can't exist without the parent, such as a user's blogs;
  - `restrict_on_delete()` when the parent must not disappear while children exist;
  - `null_on_delete()` on a column made `.nullable()` before `constrained()`.
- An owned record gets `table.foreign_id("user_id").constrained().cascade_on_delete();`, the column behind the model's `user_id` and `#[belongs_to] user`.
- PostgreSQL doesn't index foreign keys by itself. Index the columns that queries filter or sort on. The owner-scoped list (`WHERE user_id = ? ORDER BY id DESC`) and the cascade delete use `table.index(["user_id", "id"]);`, named `blogs_user_id_id_index` by default. When you add a filter or sort column to the list, extend or add an index to match.
- For a one-to-one profile, add `table.unique(["user_id"]);` to the foreign key. This enforces **at most one** profile per user. When every user must have a profile, create both in one transaction and backfill existing users. For a database guarantee on PostgreSQL, the example app also uses a deferred reverse foreign key from `users.id` to `profiles.user_id`, checked at commit. Account for it in factories and test the constraint explicitly.

The blog migration includes the owner and the title mapped by `create_blog`.

```rust
// database/migrations/2026_12_05_143000_create_blogs_table.rs
use laravel::db::Transaction;

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema()
        .create("blogs", |table| {
            table.id();
            table.foreign_id("user_id").constrained().cascade_on_delete();
            table.string("title");
            table.timestamps();

            table.index(["user_id", "id"]);
        })
        .await
}
```

## Changing a table that holds data

- Adding a required column to a table with rows takes three steps:
  1. Add it as `.nullable()`, or with a `.default(..)`.
  2. Backfill it, in the same migration for a small table, or in batches with `&Connection` for a large one.
  3. Make it required in a later migration with `.change()`.
- `.change()` replaces the whole column definition, so repeat every modifier the column keeps. On PostgreSQL, a type change that needs a cast uses `.using(db::raw!(..))`.
- Before narrowing a type, adding a constraint or removing an enum variant, check the existing rows, and backfill or fix them first.
- On busy production tables, build PostgreSQL indexes with `.online()` in a non-transactional migration. Use `.instant()` and `.lock(Lock::None)` on MySQL and MariaDB.
- Run `migrate --force` from a single deployment step, never from several servers at once.

## Verify

1. Run `laravel migrate` on a disposable local database, then `laravel migrate:fresh` to check that the whole history still builds from empty. Never run either against a shared or deployed database.
2. Run the feature tests. `refresh_database` builds each test's database from the migrations, and a plain `cargo test` rebuilds them after any migration is added, edited or removed. A model field without a matching column fails there.
3. Check keys, types, nullability, defaults, indexes and delete behaviour, and report which database engine you ran on.
