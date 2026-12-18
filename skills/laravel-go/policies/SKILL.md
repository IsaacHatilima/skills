---
name: policies
description: "Use when writing a Laravel Go ability, authorizing a bound resource, choosing 403 or 404, or exposing permission flags to Inertia."
---

# Laravel Go policies

Applies to: `handlers/<resource>/policy.go`, checks in `handler.go`, and shared abilities in `policies/`.

Read the project's `auth-and-authorization` skill and the installed `authorization.md`. Keep a domain's private abilities in its `policy.go` beside `handler.go`. This takes precedence over starter examples that put every ability below the model.

## Decide who can do what

For private posts, use a closure over the bound record. In `handlers/posts/policy.go` import `context`, `go.laravel.com/auth` and the project's `models` package.

```go
func viewPost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		if post.UserID != user.ID {
			return auth.DenyAsNotFound()
		}
		return nil
	}
}
```

Use `auth.Allow(condition)` for an ordinary 403 when the record may be known. Use `auth.DenyAsNotFound()` consistently when revealing existence would cross a privacy boundary. An unknown resource should look the same as a hidden one. Check view, update and delete independently. Name a common predicate only when the permissions truly coincide.

## Enforce before disclosing data

1. Put the appropriate authentication middleware on the route. An `auth.Ability` requires an actor. A genuinely public operation with different guest permissions can use `auth.GuestAbility` and handle a nil user explicitly.
2. Resolve a bound model or parent-scoped child. Pass the same record into `auth.Authorize(r, viewPost(&post))` and the action. Return `web.Fail(err)` on denial. Check a restricted create operation against its parent or actor, and authorize both sides of a transfer.
3. Check permissions before validation that could disclose a protected value. The handler imports its child `validation` package, so that package cannot import a policy from the handler. Keep the call in the handler. If several domains need the ability, move it to `policies/post.go` and export it there.
4. Scope list queries in the action before counting or paginating. If the policy needs membership facts, load them through a focused action. Propagate lookup failures separately from denials. Recheck mutable preconditions at write time when a concurrent change matters.

Use `allowed, err := auth.Can(r, viewPost(&post))` for UI hints. Handle the error before passing the boolean to the page. Protect the endpoint even if the page hides the control. For background work, decide which actor has authority when the job runs and reload any permissions that may have changed.

Exercise owner, other user, guest, missing record and mismatched parent. Combine unauthorized access with invalid input to prove permission checks run before field feedback. Assert no write or dispatch on each failure.
