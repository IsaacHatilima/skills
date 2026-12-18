---
name: validation
description: "Use when adding or reviewing Laravel Go request bodies, filters, query parameters, typed input, validation rules, normalization, files or PATCH semantics."
---

# Laravel Go validation

Applies to: `handlers/<resource>/validation/<operation>_validation.go` and reusable rules under `rules/`.

Use the project's `validation-and-input` and the installed `validation.md` and `requests.md`. The project layout changes where the starter examples live. Each operation owns its input type, tags, reader, defaults, rules and one-off rule functions in its own file. No form definitions, `r.Validate`, `r.Query`, `rule.Field` or hand-written input checks in `handler.go`.

## Body input

In `handlers/posts/validation/create_post_validation.go` use the local package `validation`. Within this file `validation.For` names the imported framework package. From `handler.go` the call is `validation.ReadCreatePost(r)`.

```go
package validation

import (
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type CreatePost struct {
	Title string `json:"title"`
}

func (f *CreatePost) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Title, rule.Required, rule.Max(255)),
	)
}

func ReadCreatePost(r *web.Request) (CreatePost, error) {
	return r.Validate[CreatePost]()
}
```

Declare exact `json` names for accepted fields, including nested structs. Bind to a dedicated input type. Owner, tenant, roles and verification state come from trusted context. Use the same rule limits as the database and put any unique constraint in the schema too. A validation lookup cannot prevent concurrent inserts.

The handler passes a reader error straight to `web.Fail(err)`. A rule failure on a web form redirects back with field errors. A JSON validation failure returns 422. Preserve decoding and infrastructure errors as returned. Keep side effects out of the reader, including for live validation requests.

## Query input

Read query parameters separately from the body. For `list_posts_validation.go` add `go.laravel.com/pagination` to the imports above. Read the page here too, so the handler only forwards the accepted sort and page to the action.

```go
type ListPosts struct {
	Sort string `json:"sort"`
}

func (f *ListPosts) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Sort, rule.In("newest", "title")),
	)
}

func ReadListPosts(r *web.Request) (ListPosts, pagination.Page, error) {
	filters := ListPosts{Sort: "newest"}
	err := r.QueryInto(&filters)
	return filters, r.Page(15), err
}
```

`r.QueryInto` restores the starting value on invalid optional input. `r.Query[T]` starts with zero values. A missing or invalid required query parameter yields a 400. Never use an optional filter for access control. Pass validated sort choices to an action that maps them to known columns. Use a fixed page size or a bounded input, and keep pagination links consistent with the accepted filters.

Give each domain operation its own file even before it takes fields. For example, `get_post_validation.go` needs only `go.laravel.com/web`.

```go
type GetPost struct{}

func ReadGetPost(r *web.Request) (GetPost, error) {
	return r.Query[GetPost]()
}
```

Only read a body when the endpoint accepts one. A bodyless delete can have a dedicated empty input type without inventing a required payload. A static form page with no inputs needs no reader.

## Updates, transforms and rules

- For a full replacement use concrete required fields and pointers for nullable values. For PATCH use `validation.Sometimes[string]` plus `rule.Required` when a supplied title must be nonempty. `validation.Sometimes[*string]` distinguishes omission, explicit null and a supplied string. Pass presence through to the action. Test all three.
- Default middleware trims and converts empty text to null. Use `transform:"lowercase"` on a case-insensitive email when that matches storage and lookup. Keep passwords and opaque values unchanged. Use `numeric.Decimal` for exact amounts.
- Put `model.Unique` and `model.Exists` on the appropriate field. On update ignore only the trusted bound model. To pass it to the rules, initialize an unexported field on the input inside the reader and call `r.ValidateInto(&form)`. Scope related IDs to the actor's allowed records in the action.
- Check feature-local abilities in the handler before the reader. A type's `Authorize` method runs before binding, so it can only use trusted context or preloaded values. If an app uses that hook, call a shared ability from an independent package. Importing the parent handler from `validation` creates a cycle.
- A one-use custom rule stays beside its form. Move a rule to `rules/` on actual reuse. Keep state-dependent business decisions and writes in actions. For a non-HTTP caller, `validation.Validate(ctx, &input)` returns field failures and a separate error for rules that could not run. Check both.
