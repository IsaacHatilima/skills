---
name: handlers
description: "Use when adding Laravel Go routes, resource handlers, route binding, middleware, login or registration, or returning an Inertia page, redirect or JSON response."
---

# Laravel Go handlers

Applies to: `routes/{web,api}.go`, `bootstrap/app.go` and `handlers/<resource>/handler.go`.

Pair with the project's `writing-laravel-go-apps` and, for session routes, `auth-and-authorization`. Check the installed `routing.md`, `models.md`, `authentication.md` and `responses.md`. Keep the starter's resource verbs. Move its inline forms, rules and model operations to the feature's `validation/` and `actions/` files.

## Name only the routes you serve

Register browser routes under `routes.Web`. Confirm `bootstrap.Options` registers those routes and the web group has session and Inertia middleware. For `module app` import `app/handlers/posts` in the route file.

```go
route.Middleware(auth.Authenticate{}).Resource("posts", routing.Resource{
	Store: posts.Store,
	Show:  posts.Show,
})
```

This registers `POST /posts` as `posts.store` and `GET /posts/{post}` as `posts.show`. Each field you add exposes a route. Check `laravel route:list --middleware` or `go run . route:list --middleware` for the names, parameters and effective middleware. For APIs use `routes.API`, check its prefix and guard, and keep the API's response contract.

The resource's `Update` field registers both PUT and PATCH. If a form replaces the entire record and requires all fields, register just PUT on the protected router with `signedIn.Put("/posts/{post}", posts.Update).Name("posts.update")`. When the two verbs have different contracts, give each its own validation reader and test the difference.

| Handler | File in `validation/` | File in `actions/` | Input source |
|---|---|---|---|
| `Index` | `list_posts_validation.go` | `list_posts_action.go` | Query string and page |
| `Show` | `get_post_validation.go` | `get_post_action.go` | Bound post and query string |
| `Store` | `create_post_validation.go` | `create_post_action.go` | Body |
| `Update` | `update_post_validation.go` | `update_post_action.go` | Bound post and body |
| `Destroy` | `delete_post_validation.go` | `delete_post_action.go` | Bound post and any deletion input |

Register `Create` or `Edit` only for a separately addressable form page. A dialog or sheet opened on an existing page can submit directly to `Store` or `Update`. Load any necessary choices through the hosting page's action. Enforce authorization on the write itself. The frontend imports reusable endpoints directly (see `frontend`).

For publishing, give `handlers/publishedposts/` its own `Store` and `Destroy` and keep the public URI meaningful, such as `/posts/{post}/publication`.

## Keep the HTTP boundary visible

The two handlers below share `handlers/posts/handler.go`. The imports are `go.laravel.com/auth`, `go.laravel.com/inertia`, `go.laravel.com/model`, `go.laravel.com/web`, `app/models` and the domain's `actions` and `validation` packages. The corresponding definitions are in `policies`, `validation` and `actions`. Here every signed-in user may create a post and only its owner may read it.

```go
func Store(r *web.Request) *web.Response {
	input, err := validation.ReadCreatePost(r)
	if err != nil {
		return web.Fail(err)
	}

	post, err := actions.CreatePost(r, models.CurrentUser(r), input.Title)
	if err != nil {
		return web.Fail(err)
	}

	return web.RedirectRoute("posts.show", &post)
}

func Show(r *web.Request) *web.Response {
	post, err := model.FromRoute[models.Post](r)
	if err != nil {
		return web.Fail(err)
	}
	if err := auth.Authorize(r, viewPost(&post)); err != nil {
		return web.Fail(err)
	}

	if _, err := validation.ReadGetPost(r); err != nil {
		return web.Fail(err)
	}

	return inertia.Render("Posts/Show", inertia.Props{"post": actions.GetPost(post)})
}
```

- On a route protected by `auth.Authenticate{}`, pass `models.CurrentUser(r)` directly to actions that need the actor. On guest-accessible routes handle a nil user before calling an action that requires one. When creation also requires a membership or role, authorize before reading the form. For updates bind and authorize first, then call the reader and action.
- `model.FromRoute[models.BlogPost](r)` expects `{blog_post}`. Pass the parameter name for a different key. On a nested route bind the parent first, then use `model.Related[models.Post](&user).FromRoute(r)` with the defined relationship. Check access as well as parentage.
- Keep binding errors intact for the framework's 404. Pass input, authorization and unexpected failures to `web.Fail(err)`. Map a known business conflict to the intended response, such as `web.Invalid("title", message)`, without exposing an internal error string.
- Choose the success redirect by the intended destination. The example opens the new post with `web.RedirectRoute("posts.show", &post)`. To keep users on whichever page opened a dialog or sheet, discard the unused result with `_, err = actions.CreatePost(r, models.CurrentUser(r), input.Title)`, keep the error check and return `web.Back()` on success.
- Return `inertia.Render` for web pages. Use `web.JSON` for an API and set the status the endpoint promises. Keep request parsing, queries, loops assembling output and transaction handling out of this file.

## Login, registration and logout

Use a guest group with `auth.RedirectIfAuthenticated{}` for login and registration. Name the login page `login`. Protect logout with `auth.Authenticate{}` and use POST. Keep the session middleware for `models.User` on the web group.

- Login's `validation/login_validation.go` reads email, password and remember. For versions with `auth.AttemptThrottled`, the handler passes those values to `auth.AttemptThrottled(r, form.Email, form.Password, form.Remember, rate.PerMinute(5))` using the project's limit. Return `web.Fail(err)` on failure and use `auth.RedirectIntendedRoute` with an existing fallback route on success.
- For registration, validate and confirm the password in the input file. A registration action hashes the password and creates the user. After success the handler calls `auth.Login(r, &user, false)` and handles its error before redirecting.
- For logout, check the error from `auth.Logout(r)` and redirect to a public page. Session operations need the request. Keep them here. A static form or session-only operation needs no placeholder action or model.

Exercise both the authorized and denied paths with `tests.New(t)`. The test client follows local redirects by default. Chain the landing page and flash assertions after the redirect assertion on the same response.
