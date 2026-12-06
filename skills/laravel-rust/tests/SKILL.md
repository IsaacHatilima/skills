---
name: tests
description: "Use when writing, choosing, or running tests for a Laravel Rust application: feature tests for a feature's handlers, the owner, other-user and guest access matrix, validation errors, Inertia props, database state, or direct tests of shared actions and jobs."
---

# Tests

Applies to: `tests/**` and `src/testing.rs`.

This builds on the official `testing-laravel-rust-apps` skill, which covers fakes, jobs, listeners, scheduled work and time travel. Read `testing.md` in the installed docs for every request helper and assertion.

## Files

- Name each test file after its handler module: `tests/blog.rs` for `src/http/handlers/blog/`, `tests/posts.rs` for `posts`. Jobs and listeners get files of their own, as the official skill describes.
- Tests import from `app::*` and reach only `pub` items: models, factories, and shared actions in `src/actions/`. In the domain-driven layout, a feature's actions and policy are visible only inside the feature, so tests reach them through HTTP requests to the feature's handlers.
- Name each test after the behaviour it proves: `owners_manage_their_blogs`, `guests_see_published_blogs_only`.
- Every test should be able to catch a real regression. Don't test the framework, getters, or the wording of documentation.

## The access matrix

Every feature's tests cover three users on every handler, following the official endpoint checklist:

- **The owner** gets through. Assert the status or redirect, then the database state.
- **Another user** gets a 403 on `show`, `update` and `destroy` (`assert_forbidden()`), or a 404 where the policy hides the record (`assert_not_found()`). Their `index` doesn't list the record, and the record still exists after a denied delete.
- **A guest** is turned away by `Authenticate` before any handler runs:
  - In an app with a `#[laravel::auth::page(login)]` handler, browser requests are redirected to the login page: assert `assert_redirect_to(..)` with its route.
  - JSON requests, and apps without a login page, get a 401: assert `assert_unauthorized()`.
  - On a guest-visible route outside `Authenticate`, a guest the policy denies gets a 403.

Add rows for any administrator `before` override, and for guest-visible abilities (see `policies`).

These tests cover the `blog` feature that `domain-driver make:feature blog/Blog -a` generates. The app they ran in has no login page, so guests get a 401:

```rust
// tests/blog.rs
use app::models::{Blog, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn owners_manage_their_blogs(app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;

    app.post("/blog").acting_as(&owner).await.assert_redirect();
    let blog = Blog::query().first().await?.expect("store created a blog");
    assert_eq!(blog.user_id, owner.id, "the owner comes from the actor");

    app.get("/blog")
        .acting_as(&owner)
        .await
        .assert_ok()
        .assert_inertia()
        .component("Blog/Index")
        .has_count("blogs.data", 1);
    app.get(format!("/blog/{}", blog.id))
        .acting_as(&owner)
        .await
        .assert_ok()
        .assert_inertia()
        .component("Blog/Show");
    app.patch(format!("/blog/{}", blog.id))
        .acting_as(&owner)
        .await
        .assert_redirect();
    app.delete(format!("/blog/{}", blog.id))
        .acting_as(&owner)
        .await
        .assert_redirect();
    assert!(Blog::find(blog.id).await?.is_none());
    Ok(())
}

#[laravel::test]
async fn other_users_cannot_see_or_change_a_blog(app: Application) -> laravel::Result<()> {
    let blog = Blog::factory().create().await?;
    let stranger = User::factory().create().await?;

    app.get("/blog")
        .acting_as(&stranger)
        .await
        .assert_inertia()
        .has_count("blogs.data", 0);
    app.get(format!("/blog/{}", blog.id))
        .acting_as(&stranger)
        .await
        .assert_forbidden();
    app.patch(format!("/blog/{}", blog.id))
        .acting_as(&stranger)
        .await
        .assert_forbidden();
    app.delete(format!("/blog/{}", blog.id))
        .acting_as(&stranger)
        .await
        .assert_forbidden();
    assert!(Blog::find(blog.id).await?.is_some());
    Ok(())
}

#[laravel::test]
async fn guests_are_turned_away(app: Application) -> laravel::Result<()> {
    let blog = Blog::factory().create().await?;

    app.get("/blog").await.assert_unauthorized();
    app.get(format!("/blog/{}", blog.id)).await.assert_unauthorized();
    app.post("/blog").await.assert_unauthorized();
    assert_eq!(Blog::query().count().await?, 1);
    Ok(())
}
```

`.component("Blog/Index")` also fails when `resources/js/pages/Blog/Index.tsx` doesn't exist.

## Validation

- Submit web forms with `.from(url).form([..])`, as a browser does, and assert `.assert_redirect_back_with_errors(&["title"])`. Check old input with `assert_session_has_input`; password fields are never flashed.
- Send API input with `.json(json!({ .. }))` and assert `.assert_unprocessable().assert_invalid(&["title"])`.
- Cover each rule's failure, each of a rule's separate messages (`assert_invalid_messages`), a missing field versus `null` for `Option` and `Sometimes` fields, and `#[transform(..)]` reaching both the `unique` check and the stored value (see `validation`).
- A query struct never fails the page. Send a bad value (`?sort=bogus`) and assert the page still renders with the default.
- Cover the model's input transforms for each column the feature writes: names title-cased, and titles and free text stored with their first letter uppercased, on create and update (see `models`). The register tests below do this for `name`:

```rust
// tests/todo.rs
use app::models::Todo;
use laravel::model::{create, update};
use laravel::testing::prelude::*;

#[laravel::test]
async fn todo_text_starts_with_a_capital(_app: Application) -> laravel::Result<()> {
    let mut todo = create!(Todo::factory() {
        title: "clean the house",
        description: Some("before the guests arrive".to_owned()),
    })
    .await?;
    assert_eq!(todo.title, "Clean the house");
    assert_eq!(todo.description.as_deref(), Some("Before the guests arrive"));

    update!(todo { title: "buy milk" }).await?;
    assert_eq!(Todo::find_or_fail(todo.id).await?.title, "Buy milk");

    Ok(())
}
```

## Pages and props

- Assert the component and only the props the page reads: `.component("Blog/Index")`, `.has_count("blogs.data", n)` for a paginator, and `.equals("sorts", json!(..))` for enum options.
- Assert that private fields stay out, and that relations appear only where they're loaded. `.missing("blog.user.password")` and `.missing("blogs.data.0.user")` catch a model change that would leak data.
- Assert ordering with the ids your factories returned, never fixed numbers.

These two tests aren't generated. They need the `BlogSort` field from `validation`, `props! { blogs, sorts }` in `index`, and `blog.load(Blog::user)` in the `get_blog` action:

```rust
// tests/blog.rs
#[laravel::test]
async fn the_index_page_gets_sort_options_and_honours_the_sort(app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let first = Blog::factory().for_(Blog::user, &owner).create().await?;
    let second = Blog::factory().for_(Blog::user, &owner).create().await?;

    app.get("/blog")
        .acting_as(&owner)
        .await
        .assert_ok()
        .assert_inertia()
        .equals(
            "sorts",
            json!([{"value": "newest", "label": "Newest first"}, {"value": "oldest", "label": "Oldest first"}]),
        )
        .equals("blogs.data.0.id", second.id)
        .missing("blogs.data.0.user");
    app.get("/blog?sort=oldest")
        .acting_as(&owner)
        .await
        .assert_inertia()
        .equals("blogs.data.0.id", first.id);
    app.get("/blog?sort=bogus")
        .acting_as(&owner)
        .await
        .assert_ok()
        .assert_inertia()
        .equals("blogs.data.0.id", second.id);
    Ok(())
}

#[laravel::test]
async fn show_loads_the_owner_without_secrets(app: Application) -> laravel::Result<()> {
    let owner = User::factory().create().await?;
    let blog = Blog::factory().for_(Blog::user, &owner).create().await?;

    app.get(format!("/blog/{}", blog.id))
        .acting_as(&owner)
        .await
        .assert_ok()
        .assert_inertia()
        .equals("blog.user.id", owner.id)
        .has("blog.user.email")
        .missing("blog.user.password")
        .missing("blog.user.remember_token");
    Ok(())
}
```

## Test data

- Create each test's records inline with factories, so the test shows what it depends on. Pass a specific owner with `.for_(Blog::user, &owner)`, and use named states for variations: `User::factory().unverified()`, `Blog::factory().published()`. States live in the model's factory (see `models`), not in helper functions in the test file.
- Reach a factory-made owner with `User::find(blog.user_id)`.
- Check what the request wrote by reading the model (`Blog::find(id).await?.is_none()`), or with `app.assert_database_has(..)` and `assert_model_missing(..)`.

These tests go with the guest and administrator variant of `BlogPolicy` in `policies`. They aren't generated. They use two states added to the factories:

```rust
// src/models/blog.rs, in impl BlogFactory
pub fn published(self) -> Self {
    self.state(|blog, _| blog.published_at(laravel::now()))
}

// src/models/user.rs, in impl UserFactory
pub fn admin(self) -> Self {
    self.state(|user, _| user.is_admin(true))
}
```

```rust
// tests/blog.rs
#[laravel::test]
async fn guests_see_published_blogs_only(app: Application) -> laravel::Result<()> {
    let published = Blog::factory().published().create().await?;
    let draft = Blog::factory().create().await?;

    app.get(format!("/blog/{}", published.id))
        .await
        .assert_ok()
        .assert_inertia()
        .equals("can", json!({"update": false, "delete": false}));
    app.get(format!("/blog/{}", draft.id)).await.assert_forbidden();
    app.post("/blog").await.assert_unauthorized();
    Ok(())
}

#[laravel::test]
async fn admins_pass_before_and_strangers_do_not(app: Application) -> laravel::Result<()> {
    let draft = Blog::factory().create().await?;
    let stranger = User::factory().create().await?;
    let admin = User::factory().admin().create().await?;
    let url = format!("/blog/{}", draft.id);

    app.get(&url).acting_as(&stranger).await.assert_forbidden();
    app.patch(&url).acting_as(&stranger).await.assert_forbidden();
    app.get(&url)
        .acting_as(&admin)
        .await
        .assert_ok()
        .assert_inertia()
        .equals("can", json!({"update": true, "delete": true}));
    app.delete(&url).acting_as(&admin).await.assert_redirect();
    assert!(Blog::find(draft.id).await?.is_none());
    Ok(())
}

#[laravel::test]
async fn only_verified_users_create(app: Application) -> laravel::Result<()> {
    let unverified = User::factory().unverified().create().await?;
    let verified = User::factory().create().await?;

    app.post("/blog").acting_as(&unverified).await.assert_forbidden();
    assert_eq!(Blog::query().count().await?, 0);
    app.post("/blog").acting_as(&verified).await.assert_redirect();
    assert_eq!(Blog::query().count().await?, 1);
    Ok(())
}
```

## Login and register

Login and register have no owner and no policy, so the access matrix becomes "guests get through, signed-in users are sent away". Their tests cover:

- the form page for guests;
- a successful login or registration, with `assert_authenticated_as`, and a failure, with `assert_guest`;
- the email's `#[transform(lowercase)]` reaching both `attempt` and `unique`;
- each password error on its own field: a mismatch only on `password_confirmation`, a weak password only on `password`, and both at once on both;
- the name title-cased by the model's hooks on create, update and factory writes (`names_are_title_cased_on_create_and_update`), and passwords kept exactly as typed, spaces included (`passwords_keep_their_spaces`);
- the throttle;
- `RedirectIfAuthenticated` on the forms;
- logout, and guests being sent to the login page from it;
- the shared `user` prop, without its hidden fields.

```rust
// tests/login.rs
use app::models::User;
use laravel::model::create;
use laravel::testing::prelude::*;

#[laravel::test]
async fn guests_see_the_login_page(app: Application) -> laravel::Result<()> {
    app.get("/login")
        .await
        .assert_ok()
        .assert_inertia()
        .component("Login/Create");

    Ok(())
}

#[laravel::test]
async fn users_log_in_and_go_home(app: Application) -> laravel::Result<()> {
    let user = create!(User::factory() { email: "taylor@laravel.com" }).await?;

    app.post("/login")
        .form([("email", "Taylor@Laravel.com"), ("password", "password")])
        .await
        .assert_redirect_to("/")
        .assert_authenticated_as(&user);

    Ok(())
}

#[laravel::test]
async fn a_wrong_password_stays_a_guest(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.post("/login")
        .form([("email", user.email.as_str()), ("password", "wrong")])
        .await
        .assert_invalid(&["email"])
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn the_sixth_failed_login_is_throttled(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    for _ in 0..5 {
        app.post("/login")
            .form([("email", user.email.as_str()), ("password", "wrong")])
            .await
            .assert_invalid(&["email"]);
    }

    app.post("/login")
        .form([("email", user.email.as_str()), ("password", "password")])
        .await
        .assert_too_many_requests()
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn signed_in_users_skip_the_login_page(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get("/login").acting_as(&user).await.assert_redirect_to("/");

    Ok(())
}

#[laravel::test]
async fn users_log_out(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.delete("/logout")
        .acting_as(&user)
        .await
        .assert_redirect_to("/")
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn guests_cant_log_out(app: Application) -> laravel::Result<()> {
    app.delete("/logout").await.assert_redirect_to("/login");

    Ok(())
}

#[laravel::test]
async fn pages_share_the_signed_in_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().create().await?;

    app.get("/").await.assert_inertia().equals("user", json!(null));

    app.get("/")
        .acting_as(&user)
        .await
        .assert_inertia()
        .equals("user.name", json!(user.name))
        .missing("user.password")
        .missing("user.remember_token");

    Ok(())
}
```

```rust
// tests/register.rs
use app::models::User;
use laravel::model::{create, update};
use laravel::testing::prelude::*;

#[laravel::test]
async fn guests_see_the_register_page(app: Application) -> laravel::Result<()> {
    app.get("/register")
        .await
        .assert_ok()
        .assert_inertia()
        .component("Register/Create");

    Ok(())
}

#[laravel::test]
async fn people_register_and_are_logged_in(app: Application) -> laravel::Result<()> {
    let response = app
        .post("/register")
        .form([
            ("name", "Taylor"),
            ("email", "Taylor@Laravel.com"),
            ("password", "secret-password"),
            ("password_confirmation", "secret-password"),
        ])
        .await;

    let user = User::first_where(User::email.eq("taylor@laravel.com"))
        .await?
        .expect("registered");

    response.assert_redirect_to("/").assert_authenticated_as(&user);

    Ok(())
}

#[laravel::test]
async fn an_email_is_taken_in_any_case(app: Application) -> laravel::Result<()> {
    create!(User::factory() { email: "taylor@laravel.com" }).await?;

    app.post("/register")
        .form([
            ("name", "Taylor"),
            ("email", "TAYLOR@laravel.com"),
            ("password", "secret-password"),
            ("password_confirmation", "secret-password"),
        ])
        .await
        .assert_invalid_messages(&[("email", "has already been taken")])
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn a_mismatch_errors_on_the_confirmation_only(app: Application) -> laravel::Result<()> {
    app.post("/register")
        .form([
            ("name", "Taylor"),
            ("email", "taylor@laravel.com"),
            ("password", "secret-password"),
            ("password_confirmation", "something-else"),
        ])
        .await
        .assert_invalid_messages(&[("password_confirmation", "must match password")])
        .assert_valid(&["name", "email", "password"])
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn a_weak_password_errors_on_the_password_only(app: Application) -> laravel::Result<()> {
    app.post("/register")
        .form([
            ("name", "Taylor"),
            ("email", "taylor@laravel.com"),
            ("password", "short"),
            ("password_confirmation", "short"),
        ])
        .await
        .assert_invalid(&["password"])
        .assert_valid(&["password_confirmation"])
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn a_weak_mismatched_password_errors_on_both_fields(app: Application) -> laravel::Result<()> {
    app.post("/register")
        .form([
            ("name", "Taylor"),
            ("email", "taylor@laravel.com"),
            ("password", "short"),
            ("password_confirmation", "other"),
        ])
        .await
        .assert_invalid(&["password", "password_confirmation"])
        .assert_guest();

    Ok(())
}

#[laravel::test]
async fn names_are_title_cased_on_create_and_update(app: Application) -> laravel::Result<()> {
    app.post("/register")
        .form([
            ("name", "  jack o'neil "),
            ("email", "jack@laravel.com"),
            ("password", "secret-password"),
            ("password_confirmation", "secret-password"),
        ])
        .await
        .assert_redirect_to("/");

    let mut user = User::first_where(User::email.eq("jack@laravel.com"))
        .await?
        .expect("registered");
    assert_eq!(user.name, "Jack O'neil");

    update!(user {
        name: "mary-jane smith"
    })
    .await?;
    assert_eq!(User::find_or_fail(user.id).await?.name, "Mary-Jane Smith");

    let user = create!(User::factory() { name: "élodie da silva" }).await?;
    assert_eq!(User::find_or_fail(user.id).await?.name, "Élodie Da Silva");

    Ok(())
}

#[laravel::test]
async fn passwords_keep_their_spaces(app: Application) -> laravel::Result<()> {
    app.post("/register")
        .form([
            ("name", "Jack"),
            ("email", "jack@laravel.com"),
            ("password", " secret-password "),
            ("password_confirmation", " secret-password "),
        ])
        .await
        .assert_authenticated();

    // Each request starts without cookies, so these log in as a guest would...
    app.post("/login")
        .form([("email", "jack@laravel.com"), ("password", "secret-password")])
        .await
        .assert_guest();

    app.post("/login")
        .form([("email", "jack@laravel.com"), ("password", " secret-password ")])
        .await
        .assert_authenticated();

    Ok(())
}
```

- The factory's password is `"password"`, so a login test can post it. To log in a user with other columns, override them: `create!(User::factory() { email: "taylor@laravel.com" })`.
- The throttle test posts the right password on the sixth try and still gets a 429. That proves the limit runs before `attempt`.
- `guests_cant_log_out` expects a redirect to `/login` because `login::create` is marked `#[laravel::auth::page(login)]`. Without the mark, it would get a 401.

## The test database

- Keep `refresh_database()` in `src/testing.rs`. Each test borrows its own numbered copy of the database (`laravel_1`, `laravel_2`, …) and runs in a transaction that's never committed. So tests, and separate `cargo test` processes, run in parallel safely. On PostgreSQL and MySQL, the database user needs permission to create databases.
- The copies are rebuilt when application code changes, including any migration added, edited or removed (`build.rs` reruns when `database/migrations` changes). Changing only tests doesn't rebuild them. To force a rebuild, for example after editing a file a migration reads, `touch src/app.rs` first.
- IDs keep counting between tests, so never assert a fixed id like `1`. Create tables in migrations, never in tests.

## Shared actions and background work

- Call a shared action in `src/actions/` directly from a `#[laravel::test]` that takes `_app: Application`, when that's simpler than going through HTTP. Cover its writes, scoping, business failures and rollback (see `actions`).
- Fake mail, notifications, the queue, the HTTP client and storage, and bind each fake to a named variable. Keep your own actions, models and policies real. Test jobs and listeners directly in their own files, as the official skill describes.

## Running tests

- While working, run the changed feature and its callers: `cargo test --test blog` runs one file, and `cargo test owners_manage` runs the tests whose names match.
- Before opening a PR, run the full suite with `cargo test` (or `cargo nextest run`), plus `cargo fmt --check` and `cargo clippy --all-targets`. A passing feature file doesn't replace the full run.
- Report the database engine the tests ran on, and anything they didn't exercise.
- The test client runs in process, not through a proxy, so it can't reproduce scheme or proxy behaviour. Its redirects come back as `https://` whether or not `trust_proxies` is set, so a test for a missing `trust_proxies` passes either way. To verify it, send a form POST with curl through the real proxy URL and check that the `location` header starts with `https://` (see `security`).
