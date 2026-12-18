---
name: actions
description: "Use when creating or reviewing a Laravel Go domain action that loads records, applies a business rule, writes data, manages a transaction or returns a projection."
---

# Laravel Go actions

Applies to: `handlers/<resource>/actions/<operation>_action.go` and shared domain operations in `actions/<domain>.go`.

Use the project's `writing-laravel-go-apps` and `database-and-models` with the installed `models.md`, `database.md` and `pagination.md`. Each domain operation has its own function and file, including simple queries. Keep a handler's transport types, validation and response choices outside the action.

## Create and show

When the caller already has the authenticated user, pass that `*models.User` directly to the action. Treat it as read-only. Derive ownership and query scope from the same model inside the action. This keeps the signature independent of the key type and avoids loading the user again.

In `handlers/posts/actions/create_post_action.go` use `package actions` and import `context`, `fmt`, `go.laravel.com/model` and the app's `models` package. Here the owner is the signed-in user and only the title comes from the form.

```go
func CreatePost(ctx context.Context, user *models.User, title string) (models.Post, error) {
	post := models.Post{UserID: user.ID, Title: title}
	if err := model.Create(ctx, &post); err != nil {
		return models.Post{}, fmt.Errorf("create post: %w", err)
	}

	return post, nil
}
```

For several fields, use a small action-owned parameter type and map the accepted fields explicitly. Keep caller-supplied values distinct from the trusted owner or parent. Never pass a request, a whole client-populated model or an unrestricted update map.

Follow the relationship's stored key. With `posts.user_id` referencing `users.id`, `user.ID` works for integers, UUIDs and ULIDs as long as `Post.UserID` has the matching type. Binding a route by slug leaves that relationship unchanged. When the actor acts for another owner, pass the authorized owner separately.

For an operation whose callers only have a trusted key and need no other user data, accept the model's actual key type. Avoid a database read solely to construct an argument.

In `get_post_action.go` the handler has already bound the post and checked access. Return just what the page needs. A pure projection needs neither a context nor a second read. Match `PostDetails.ID` to `Post.ID`. This example imports `uuid` and the app's `models` package.

```go
type PostDetails struct {
	ID    uuid.UUID `json:"id"`
	Title string    `json:"title"`
}

func GetPost(post models.Post) PostDetails {
	return PostDetails{ID: post.ID, Title: post.Title}
}
```

## List within the actor's scope

In `list_posts_action.go` take the `pagination.Page` and sort returned by `validation.ReadListPosts`. Keep filter parsing and defaults in `list_posts_validation.go`. The following imports `context`, `fmt`, `net/url`, `go.laravel.com/model`, `go.laravel.com/pagination` and the app's `models`.

```go
func ListPosts(
	ctx context.Context,
	user *models.User,
	sort string,
	page pagination.Page,
) (*pagination.Paginator[models.Post], error) {
	query := model.Query[models.Post]().WhereEq("user_id", user.ID)
	if sort == "title" {
		query = query.OrderBy("title").OrderBy("id")
	} else {
		query = query.Latest("created_at").OrderByDesc("id")
	}

	posts, err := query.Paginate(ctx, page)
	if err != nil {
		return nil, fmt.Errorf("list posts: %w", err)
	}

	return posts.Appends(url.Values{"sort": {sort}}), nil
}
```

- Apply the actor or tenant constraint before optional filters, counts and pagination. Group OR conditions so they cannot escape that constraint. Map sort choices to code-owned columns and directions. Bind values and include a unique tie-breaker.
- Load only required relations with `With` or counts with `WithCount`. Return a paginator of models only when all serialized columns belong in the response. Otherwise use the paginator's `Map` method to project the items while preserving links and metadata.
- `Appends` returns a new paginator. Include only accepted parameters. Copying an entire request query string can leak unrelated values into page URLs.

## Mutations and reuse

Use `model.Save(ctx, &post)` when saving a changed record and `model.Update` with an explicit `db.Values` field list for partial updates. Preserve the presence flag for `validation.Sometimes` fields. Distinguish an expected business conflict with a typed or sentinel error. Wrap unexpected errors with `%w` so callers can inspect the cause. The handler decides which errors become field feedback.

Use `db.Transaction(ctx, func(ctx context.Context) error { ... })` when changes must succeed together. Pass the callback context to every read, write and dispatch, including helper calls. Recheck mutable state with a conditional write or a lock inside the transaction. Back uniqueness with a database constraint. Use `date.Now(ctx)` for time-dependent decisions.

Dispatch through the transaction context for work that depends on committed rows. Keep irreversible calls out of retried callbacks. A post-commit dispatch failure cannot undo the write. When delivery is essential, persist retryable work with the change and make consumers idempotent.

Move an operation to `actions/posts.go` on its second independent caller. Keep the same explicit actor and domain inputs. A job or command has no browser session. Give it a defined authority and recheck relevant state rather than relying on a handler that never ran.
