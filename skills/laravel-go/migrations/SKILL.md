---
name: migrations
description: "Use when creating or registering a Laravel Go migration, changing schema, keys or indexes, or planning a backfill on existing data."
---

# Laravel Go migrations

Applies to: `database/migrations/`, `database/schema/` and migration wiring in `bootstrap/app.go`.

Pair with `database-and-models`. Read the installed `migrations.md` and `schema.md` for the selected database driver. Check existing migration names, the schema dump if present, and the model's key types before adding a file.

## Generate and register

Run `laravel make:migration create_posts_table` from the module root, or `go run . make:migration create_posts_table` using the app. Check both the new timestamped Go file and the `migrations.All` entry in `database/migrations/migrations.go`. A manually added function also needs an entry with its unique timestamped name and `Run` function. Check that `bootstrap.Options` registers `migrations.All`.

In the generated file use `package migrations` with `context` and `go.laravel.com/schema`. For posts that must have an existing user and whose deletion is handled separately, keep a foreign key without a cascade.

```go
func createPostsTable(ctx context.Context) error {
	return schema.Create(ctx, "posts", func(table *schema.Blueprint) {
		table.ID()
		table.ForeignID("user_id").Constrained()
		table.String("title")
		table.Timestamps()

		table.Index("user_id", "created_at", "id")
	})
}
```

Match the owner key type and choose a deletion rule from the actual lifecycle. The index above supports a user's newest posts with an ID tie-breaker. Check the real query before adding more. Enforce uniqueness at the correct scope in the database even when validation checks it too. For framework-managed tables prefer the installed helper, such as `queue.CreateTables` or `workflow.CreateTables`, and check whether it is already registered.

## Change data safely

- Migrations are forward-only. Leave a migration that has run outside a private disposable environment intact. Ship a new migration to correct it. Removing its Go function does not undo its SQL.
- Use the supplied `ctx` in every schema, database or model call. Migrations normally run in a transaction. MySQL and MariaDB DDL can commit implicitly. Split changes so a partial failure has a clear recovery path.
- For a required column on existing rows, introduce a compatible nullable column or default first. Deploy compatible writes, backfill in stable key order, verify missing or duplicate values, then add the final constraint. Delay dropping old columns until old writers are gone.
- For large tables, check locking and the driver's online index support. Use `NoTransaction` only for an operation that needs it, with a plan for retries after partial completion. Avoid depending on the current application's changing model shape in a historical backfill.

## Verify

Use a disposable database on the target engine. Check `go run . migrate:status`, run `go run . migrate` and check status again. Verify both a new database and an upgrade from representative old rows for a data change. A successful build alone misses an unregistered migration. Check the model, factory, validation limits and ownership query together.
