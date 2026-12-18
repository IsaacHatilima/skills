---
name: tests
description: "Use when choosing, writing or running Laravel Go tests for HTTP behaviour, access control, validation, Inertia props, persistence, actions or background work."
---

# Laravel Go tests

Applies to: `tests/tests.go`, `tests/feature/*_test.go`, `tests/unit/*_test.go` and focused Go package tests.

Pair with `testing-laravel-go-apps` and the installed `testing.md`. Look up subsystem fakes and assertions in the testing section of the subsystem's guide.

## Choose the test layer

- **Feature tests** go in `tests/feature/posts_test.go` (`package feature_test`) when they need HTTP, Inertia, persistence or application services. A direct action test that writes to the database belongs here too.
- **Unit tests** go in `tests/unit/posts_test.go` (`package unit_test`) for exported domain logic that runs without the application, such as a rule deciding when a post can be published. Use plain Go tests without `tests.New(t)`. Keep tests that need unexported symbols beside their Go package.

## Set up the application for feature tests

Use `package feature_test` and the project's `tests.New(t)`. Inspect its environment, drivers and `laraveltest.RefreshDatabase` settings before running database tests. Use an isolated test configuration. The starter derives numbered test databases from the configured PostgreSQL or MySQL URL, or uses in-memory SQLite. An explicit config override may target the configured database directly. Keep request, setup and assertions on the same client and transaction.

Use `client.Create(factories.User)` and `client.Create(factories.Post.For(owner))`. Get IDs from those objects. Use `client.NewBrowser()` when testing separate cookie jars within the same application. Use `client.Context()` for direct calls needing application services and `client.ActingAs(&user).Context()` when they also need an actor.

## Choose a test for each decision

| Case | What to prove |
|---|---|
| Owner or permitted actor | Correct response or redirect, allowed fields saved, correct owner and intended effects |
| Other user or tenant | Chosen 403 or hidden 404, no data disclosure, write or dispatch |
| Guest | Web redirect to the named login route or API 401 on a protected endpoint |
| Wrong parent or missing record | 404 even when the child ID would be valid under another parent |
| Invalid form or JSON | Exact field error, web redirect or JSON 422, unchanged database |
| Bad query | Default for an optional filter, 400 for invalid required parameters, actor scope retained |
| Partial update | Omitted fields survive, permitted null clears, supplied values replace |
| List | Rows and total scoped to the actor, stable ordering on ties, preserved filters across pages |

Cover cases that apply to the endpoint. Check a denied mutation with invalid input to catch permission checks that happen too late. For login and logout assert the resulting session using `AssertAuthenticatedAs` and `AssertGuest`. Test throttling with the configured limit and test clock.

## Exercise the real boundary

For the owner-only posts example, add `tests/feature/posts_test.go` with imports `fmt`, `net/url`, `testing`, `go.laravel.com/model`, `app/database/factories`, `app/models` and `app/tests`. The example uses module path `app` and a named `login` route.

```go
func TestPostCreationUsesTheSignedInOwner(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	other := client.Create(factories.User)

	response := client.ActingAs(&owner).Post("/posts", url.Values{
		"title":   {"First post"},
		"user_id": {fmt.Sprint(other.ID)},
	})

	client.AssertDatabaseCount("posts", 1)
	post, err := model.Query[models.Post]().First(client.Context())
	if err != nil {
		t.Fatal(err)
	}
	if post.UserID != owner.ID || post.Title != "First post" {
		t.Fatalf("unexpected owner %v or title %q", post.UserID, post.Title)
	}
	response.AssertRedirectToRoute("posts.show", &post).
		AssertOK().AssertInertia("Posts/Show").
		AssertProp("post.title", "First post")
}

func TestPostTitleIsRequired(t *testing.T) {
	client := tests.New(t)
	user := client.Create(factories.User)
	client.ActingAs(&user).From("/").Post("/posts", url.Values{"title": {"   "}}).
		AssertRedirectBackWithErrors("title")
	client.AssertDatabaseCount("posts", 0)
}

func TestOnlyTheOwnerCanReadAPost(t *testing.T) {
	client := tests.New(t)
	owner := client.Create(factories.User)
	other := client.Create(factories.User)
	post := client.Create(factories.Post.For(owner))

	client.GetRoute("posts.show", &post).AssertRedirectToRoute("login")
	client.ActingAs(&owner).GetRoute("posts.show", &post).
		AssertOK().AssertInertia("Posts/Show").
		AssertProp("post.title", post.Title).
		AssertPropMissing("post.user_id")
	client.ActingAs(&other).GetRoute("posts.show", &post).AssertNotFound()
}
```

Use the application's actual encoding. Send `url.Values` for a browser form and `PostJSON` for JSON. If the project rejects unknown keys, expect rejection on the forged owner field and verify a valid create separately. For Inertia check the component name, props and excluded fields. A TypeScript build cannot verify the server payload.

For a dialog or sheet that should return to its host page, use `From` with that page's URL and `AssertRedirectBack` on success instead of asserting a redirect to the new record. If two pages host the form, exercise both origins against the same write route. Check the refreshed props on success and the field errors with no write on failure.

## Direct tests and fakes

- Lead with HTTP tests for a feature. Add a direct action test for a branch also reached by a job, command or second handler. Exercise persistence through the real test database.
- Install fakes before the request. Use `queuetest.New(client)` for dispatch, `eventtest.New(client)` for events or `mailtest.New(client)` for mail. Assert the intended payload and absence of unexpected work. The starter's sync queue otherwise runs the job during the request.
- Test the worker separately with `client.Attempt(job).AssertSucceeded()` and assert state. Exercise retries or duplicate delivery when relevant. Call listener and scheduled logic directly. Use `client.Travel` or `client.Freeze` for time.
- Run a focused test such as `go test ./tests/... -run Post -count=1`, then `go test ./...`. Report which database driver and checks actually ran.
