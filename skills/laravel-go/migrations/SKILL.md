---
name: migrations
description: "Use when creating or registering a Laravel Go migration, changing schema, keys or indexes, or planning a backfill on existing data."
---

# Laravel Go migrations

Applies to: `database/migrations/`, `database/schema/` and migration wiring in `bootstrap/app.go`.

Pair with `database-and-models`. Read the installed `migrations.md` and `schema.md` for the selected database driver. Check existing migration names, the schema dump if present, and the model's key types before adding a file.

## Primary and foreign keys

**Use a UUID primary key by default for new tables.** Replace a generated `table.ID()` with `table.UUID("id").Primary()` unless the project explicitly specifies another key type or an installed package requires an integer ID. Verify the requirement in the package's schema or API and limit the exception to the affected tables.

Match each foreign key to the column it references. Use `table.ForeignUUID("user_id").Constrained()` for a UUID `users.id`. If the existing users table uses `table.ID()`, use `table.ForeignID("user_id").Constrained()` and keep `posts.id` a UUID. Leave existing primary keys in place unless a key migration is explicitly planned.

## Generate and register

Run `laravel make:migration create_posts_table` from the module root, or `go run . make:migration create_posts_table` using the app. Check both the new timestamped Go file and the `migrations.All` entry in `database/migrations/migrations.go`. A manually added function also needs an entry with its unique timestamped name and `Run` function. Check that `bootstrap.Options` registers `migrations.All`.

In the generated file use `package migrations` with `context` and `go.laravel.com/schema`. Here `users.id` is a UUID, every post needs an owner and deletion is handled separately.

```go
func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.UUID("id").Primary()
		table.ForeignUUID("user_id").Constrained()
		table.String("title")
		table.Timestamps()

		table.Index("user_id", "created_at", "id")
	})
}
```

Choose a deletion rule from the actual lifecycle. The index above supports a user's newest posts with an ID tie-breaker. Check the real query before adding more. Enforce uniqueness at the correct scope in the database even when validation checks it too. For framework-managed tables prefer the installed helper, such as `queue.CreateTables` or `workflow.CreateTables`, and check whether it is already registered.

## Change data safely

- Migrations are forward-only. Leave a migration that has run outside a private disposable environment intact. Ship a new migration to correct it. Removing its Go function does not undo its SQL.
- Use the supplied `ctx` in every schema, database or model call. Migrations normally run in a transaction. MySQL and MariaDB DDL can commit implicitly. Split changes so a partial failure has a clear recovery path.
- For a required column on existing rows, introduce a compatible nullable column or default first. Deploy compatible writes, backfill in stable key order, verify missing or duplicate values, then add the final constraint. Delay dropping old columns until old writers are gone.
- For large tables, check locking and the driver's online index support. Use `NoTransaction` only for an operation that needs it, with a plan for retries after partial completion. Avoid depending on the current application's changing model shape in a historical backfill.

## Verify

Use a disposable database on the target engine. Check `go run . migrate:status`, run `go run . migrate` and check status again. Verify both a new database and an upgrade from representative old rows for a data change. A successful build alone misses an unregistered migration. Check the model, factory, validation limits and ownership query together.
