---
name: models
description: "Use when defining Laravel Go models, ownership, columns, relationships, scopes, factories or value enums, or addressing repeated queries and unintended serialization."
---

# Laravel Go models

Applies to: `models/*.go`, `database/factories/*.go` and relationship loading in actions.

Pair with `database-and-models`. Read `models.md`, `model-relationships.md` and `factories.md` in the installed module. Keep columns, relationships and model-specific value types together. The feature's abilities live in `handlers/<resource>/policy.go` and its queries in `actions/`.

## Primary keys

**Use `uuid.UUID` as the default primary key type for new models.** Choose another type only when the project explicitly specifies one or an installed package requires an integer ID for that model. For existing tables, match the stored key type. With `table.UUID("id").Primary()` in the migration, leave `ID` at its zero value so `model.Create` generates a UUIDv7.

## Map the schema once

In `models/post.go`, import `time`, the standard library's `uuid` and `go.laravel.com/model`. Here both `posts.id` and `users.id` are UUIDs.

```go
type Post struct {
	model.Model

	ID        uuid.UUID `json:"id"`
	UserID    uuid.UUID `json:"user_id"`
	Title     string    `json:"title"`
	CreatedAt time.Time `json:"created_at"`
	UpdatedAt time.Time `json:"updated_at"`

	User *User `json:"user,omitzero" model:"belongs_to"`
}
```

- Match `Post.UserID` to `User.ID`. If the existing `User.ID` is `int64`, use `int64` for `Post.UserID` and keep `Post.ID` as `uuid.UUID`. For a string ULID both user key fields use `string`, with `db:",ulid"` on the generated primary key only. For a slug stored as the primary key, assign the string to `User.ID` when creating the user. Check `AuthIdentifier()` and factories when changing user key types.
- A route like `/users/{user:slug}` looks up a user by slug. If `posts.user_id` references `users.id`, still use `user.ID` for ownership. If the schema explicitly references `users.slug`, use the matching field for writes, filters and policy checks, and declare the relationship keys, for example `model:"belongs_to,foreign_key=user_slug,owner_key=slug"`.
- Use pointers for nullable columns and `db:",default"` when inserts can rely on database defaults. Test a valid zero value separately from an omitted default. Use `numeric.Decimal` for exact decimal columns.
- Keep `json:"-"` on passwords, remember tokens, hashes and other secrets. Use a projection when different audiences should see different fields. Check loaded relationships for fields the parent cannot disclose.
- For a closed business choice use a named Go type with constants for stable stored values. Keep labels and selectable options next to that type. A named string alone still accepts unknown values. Validate allowed choices at the boundary and enforce the invariant for other writers.
- Keep input-only normalization in the validation file. For an invariant across imports, HTTP and jobs, use the same domain write path and cover it directly. Check whether bulk writes bypass any model hook you rely on.

## Relationships and loading

Name relations explicitly when multiple foreign keys target the same model. Add the inverse relation where it is used, such as a user's `Posts []Post` with `model:"has_many"` for parent-scoped binding. Relation names in `With` and `Related` must match the declared relationship.

Laravel Go does no implicit lazy loading. In a list action use `With("user")` for displayed users or `WithCount` for totals. Keep per-row lookups out of loops, projections and permission checks. Put reusable query constraints in named scopes. Apply actor and tenant constraints in the action for every entry point.

The `model.Model` embed tracks load state. With `json:"user,omitzero"` an unloaded relation can be absent while a loaded missing relation is null. Use `post.RelationLoaded("user")` to distinguish them. Keep frontend types and tests aligned with the actual response.

## Factories

For `database/factories/post.go` import `go.laravel.com/factory` and the app's `models` package. Use the existing `User` factory in the same package.

```go
var Post = factory.New(func(fake *factory.Faker) models.Post {
	return models.Post{Title: fake.Sentence()}
}).For(User)
```

Override the owner with `client.Create(factories.Post.For(owner))`. Use a named relation if two relationships match. Prefer a named state for a meaningful variation, with times from `fake.Now()`. Verify an insert, a reload and the relationship or projection through the calling action. Use the actual IDs produced by the factories.
