---
name: architecture
description: "Use when starting a Laravel Go feature, organizing packages by domain, sharing an operation, or deciding where handlers, validation, policies and queries belong."
---

# Laravel Go architecture

Applies to: Go apps using `go.laravel.com`, including `handlers/`, `routes/`, `models/`, `actions/`, `services/` and `resources/js/`.

Read the project's `writing-laravel-go-apps` skill and the installed `structure.md`, `context.md` and relevant subsystem guide. Run `.agents/skills/writing-laravel-go-apps/scripts/docs-path.sh` from the app root, or `go list -m -f '{{.Dir}}/docs' go.laravel.com`. Use the version the app builds against. The domain boundaries below replace the starter examples that put form types and simple model calls in handlers.

## One domain at a time

For a posts feature that creates and displays a post, start with these files. Add other operations as routes need them. Create the tree by hand when the project has no Go scaffolder.

```text
routes/web.go
handlers/posts/
  handler.go                              package posts
  policy.go                               package posts
  validation/
    create_post_validation.go             package validation
    get_post_validation.go
  actions/
    create_post_action.go                 package actions
    get_post_action.go
models/post.go
database/factories/post.go
database/migrations/<timestamp>_create_posts_table.go
database/migrations/migrations.go
resources/js/pages/Posts/Show.tsx
tests/feature/posts_test.go
```

Read the module path from `go.mod`. For `module app` the handler imports `app/handlers/posts/actions` and `app/handlers/posts/validation`. Inside the validation package the framework's `go.laravel.com/validation` provides `validation.For`. Alias imports only where two packages actually share a name in the same file.

| Concern | Owner |
|---|---|
| Route names, groups, middleware | `routes/web.go` or `routes/api.go`, global wiring in `bootstrap/app.go` |
| Binding, permission check, calling the input reader and action, choosing a response | `handler.go` |
| Decisions about a user's access to the loaded record | `policy.go`, same package as the handler |
| Request and query types, decoding, defaults, transforms and rules | `validation/<operation>_validation.go` |
| Business decisions, queries, writes, transaction, return shape | `actions/<operation>_action.go` |
| Columns, relationships, model-specific enums and scopes | `models/<entity>.go` |
| Configuration and construction of app services | `bootstrap/app.go` and `services/services.go` |
| Domain page components, hooks and types used by several pages | `resources/js/pages/Posts/{components,hooks,types}/` |

## Trace a request

1. A route runs its middleware. The handler resolves the actor and any bound models, then checks the feature policy before exposing data or running a sensitive validation rule.
2. The handler calls the operation's reader in `validation/`. The reader returns typed input or a framework error. No anonymous forms, tag definitions, parsing or rule lists in `handler.go`.
3. The handler calls the operation's function in `actions/` with the request as `context.Context`, trusted actor or bound record, and allowed values. Only framework binding, current-user lookup, session authentication and validation rules such as `model.Unique` perform lookups outside the action. An extra lookup for a policy goes through an action.
4. The action returns a result or error. The handler owns `web.Fail`, JSON, redirects and Inertia. A queue worker or command calling shared business logic needs no HTTP request.

## Names and dependencies

Use lowercase resource packages such as `posts` or `blogposts`. Use Go names like `CreatePost` and snake-case files like `create_post_action.go`. Separate the action and input for each CRUD operation, even when the action just returns a projection or the query has no fields yet. Keep only the endpoints the feature exposes. A page that only renders a static form needs no empty database operation.

Keep dependencies pointing away from HTTP. The parent imports both child packages. Neither child imports the parent. Call the local policy from the handler so a validation type never needs to import `posts`. Pass concrete values or an action-owned parameter type to the action. Keep HTTP structs local to their endpoint.

When a job, command, API or another domain needs the same operation, move that function and its parameter/result types to `actions/posts.go` in the app's `actions` package. Update callers and remove the old copy. Move a shared ability to `policies/post.go` and a reusable rule to `rules/`. Keep a second endpoint's input separate even when its fields currently match. Check the import graph when a job calls an action that dispatches work. A domain event and listener can separate those dependencies.

Follow existing service wiring with `services.New` and `services.From(ctx)`. Use concrete model queries in actions. Introduce a service only for a real dependency. Keep unrelated legacy code outside the change.
