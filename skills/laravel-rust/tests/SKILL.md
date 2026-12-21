---
name: tests
description: "Use when writing, choosing, or running tests for a Laravel Rust application: feature tests for a feature's handlers, the owner, other-user and guest access matrix, validation errors, Inertia props, database state, or direct tests of shared actions and jobs."
---

# Tests

Applies to: `tests/**` and `src/testing.rs`.

This builds on the official `testing-laravel-rust-apps` skill, which covers fakes, jobs, listeners, scheduled work and time travel. Read `testing.md` in the installed docs for every request helper and assertion.

## Files

- Group related HTTP tests in `tests/<domain>/`. For example, `tests/auth/main.rs` declares `mod login;`, `mod register;` and `mod profile;`. One small resource can use a single file such as `tests/blog.rs`. Give jobs and listeners their own tests.
- Integration tests import from `app::*`. Exercise `pub(crate)` actions through their HTTP, job or command callers. Keep internal functions private to the crate. Test a public operation directly when useful.
- Name each test after the behaviour it proves: `owners_manage_their_blogs`, `guests_see_published_blogs_only`.
- Every test should be able to catch a real regression. Don't test the framework, getters, or the wording of documentation.

## The access matrix

For owned resources, exercise each applicable actor on each handler.

- **The owner** gets through. Assert the status or redirect, then the database state.
- **Another user** gets a 403 on `show`, `update` and `destroy` (`assert_forbidden()`), or a 404 where the policy hides the record (`assert_not_found()`). Their `index` doesn't list the record, and the record still exists after a denied delete.
- **A guest** is turned away by `Authenticate` before any handler runs:
  - In an app with a `#[laravel::auth::page(login)]` handler, browser requests are redirected to the login page: assert `assert_redirect_to(..)` with its route.
  - JSON requests, and apps without a login page, get a 401: assert `assert_unauthorized()`.
  - On a guest-visible route outside `Authenticate`, a guest the policy denies gets a 403.

Add rows for any administrator `before` override, and for guest-visible abilities (see `policies`).

These tests exercise the `publishing` domain in `handlers`. They assume the app has a login page and the profile-backed shared props from `frontend`. Use `with_profile()` here because `acting_as` supplies the model directly, bypassing the session provider that normally loads the relation. Submit a real title and a forged owner, then read the result back to check both column mappings.

```rust
// tests/blog.rs
use app::models::{Blog, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn owners_manage_their_blogs(app: Application) -> laravel::Result<()> {
    let owner = User::factory().with_profile().create().await?;

    let other = User::factory().with_profile().create().await?;
    app.post("/blog")
        .acting_as(&owner)
        .form([("title", "first post"), ("user_id", other.id.to_string().as_str())])
        .await
        .assert_redirect();
    let blog = Blog::query().first().await?.expect("store created a blog");
    assert_eq!(blog.user_id, owner.id, "the owner comes from the actor");
    assert_eq!(blog.title, "First post");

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
        .form([("title", "revised"), ("user_id", other.id.to_string().as_str())])
        .await
        .assert_redirect();
    let updated = Blog::find_or_fail(blog.id).await?;
    assert_eq!(updated.title, "Revised");
    assert_eq!(updated.user_id, owner.id);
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
    let stranger = User::factory().with_profile().create().await?;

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
        .form([("title", "unexpected")])
        .await
        .assert_forbidden();
    app.delete(format!("/blog/{}", blog.id))
        .acting_as(&stranger)
        .await
        .assert_forbidden();
    assert_eq!(Blog::find_or_fail(blog.id).await?.title, blog.title);
    Ok(())
}

#[laravel::test]
async fn guests_are_turned_away(app: Application) -> laravel::Result<()> {
    let blog = Blog::factory().create().await?;

    let path = format!("/blog/{}", blog.id);
    app.get("/blog").await.assert_redirect_to("/login");
    app.get(&path).await.assert_redirect_to("/login");
    app.post("/blog").await.assert_redirect_to("/login");
    app.patch(&path).await.assert_redirect_to("/login");
    app.delete(&path).await.assert_redirect_to("/login");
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
- Cover the model's input transforms for each column the feature writes: names title-cased, and titles and free text stored with their first letter uppercased, on create and update (see `models`). The registration example below checks both profile names.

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

These tests match the sort and page props in `handlers`. The show page renders the bound blog directly, so it leaves the owner relation unloaded.

```rust
// tests/blog.rs
#[laravel::test]
async fn the_index_page_gets_sort_options_and_honours_the_sort(app: Application) -> laravel::Result<()> {
    let owner = User::factory().with_profile().create().await?;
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
async fn show_keeps_the_owner_relation_private(app: Application) -> laravel::Result<()> {
    let owner = User::factory().with_profile().create().await?;
    let blog = Blog::factory().for_(Blog::user, &owner).create().await?;

    app.get(format!("/blog/{}", blog.id))
        .acting_as(&owner)
        .await
        .assert_ok()
        .assert_inertia()
        .equals("blog.user_id", owner.id)
        .missing("blog.user");
    Ok(())
}
```

## Test data

- Create each test's records inline with factories, so the test shows what it depends on. Pass a specific owner with `.for_(Blog::user, &owner)`, and use named states for variations: `User::factory().unverified()`, `Blog::factory().published()`. States live in the model's factory (see `models`), not in helper functions in the test file.
- Reach a factory-made owner with `User::find(blog.user_id)`.
- Check what the request wrote by reading the model (`Blog::find(id).await?.is_none()`), or with `app.assert_database_has(..)` and `assert_model_missing(..)`.

These tests go with the guest and administrator variant of `BlogPolicy` in `policies`. They use two states added to the factories:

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
    app.post("/blog").await.assert_redirect_to("/login");
    Ok(())
}

#[laravel::test]
async fn admins_pass_before_and_strangers_do_not(app: Application) -> laravel::Result<()> {
    let draft = Blog::factory().create().await?;
    let stranger = User::factory().with_profile().create().await?;
    let admin = User::factory().with_profile().admin().create().await?;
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
    let unverified = User::factory().with_profile().unverified().create().await?;
    let verified = User::factory().with_profile().create().await?;

    app.post("/blog")
        .acting_as(&unverified)
        .form([("title", "A blog")])
        .await
        .assert_forbidden();
    assert_eq!(Blog::query().count().await?, 0);
    app.post("/blog")
        .acting_as(&verified)
        .form([("title", "A blog")])
        .await
        .assert_redirect();
    assert_eq!(Blog::query().count().await?, 1);
    Ok(())
}
```

## Authentication and profile settings

These examples assume a dashboard, email verification, and a required profile. Add each module to `tests/auth/main.rs`. Use the actual routes, configured password rules and mailer for the app. Use `mail::fake()` to check queued delivery without contacting a mail provider.

- Exercise guest access, redirects for signed-in users, email normalization, wrong passwords, rate limits, logout and the shared user props. When two-factor login is enabled, verify that the pending user stays a guest until the challenge succeeds.
- Cover independent field failures. A weak password should fail on `password`, a mismatch on `password_confirmation`, and both together on both fields. Check leading and trailing spaces survive in passwords.
- Assert the database state after registration, including the link between the new user and profile, casing, ignored fields and no partial rows on failure. Assert queued mail separately from synchronous delivery. A duplicate caught by validation alone does not exercise a concurrent unique-index violation.
- Check settings access for guests, unverified users and users without a recent password confirmation. Exercise each protected method directly.
- When the session provider loads the profile once, count profile reads using `db::listen` on a request with real login cookies. An `acting_as` user with a preloaded profile can bypass that lookup. A subsequent request should see updates.

```rust
// tests/auth/login.rs
use app::models::User;
use laravel::testing::prelude::*;

#[laravel::test]
async fn sign_in_and_out_of_the_dashboard(app: Application) -> laravel::Result<()> {
    let user = User::factory().with_profile().create().await?;
    app.get("/login").await.assert_inertia().component("Auth/Login/Create");
    app.get("/dashboard").await.assert_redirect_to("/login");
    let login = app
        .post("/login")
        .form([
            ("email", user.email.to_uppercase().as_str()),
            ("password", "password"),
            ("remember", "on"),
        ])
        .await;
    login.assert_authenticated_as(&user).assert_redirect_to("/dashboard");
    app.get("/dashboard")
        .with_cookies_from(&login)
        .await
        .assert_inertia()
        .component("Dashboard/Index")
        .equals("user.email", &user.email)
        .missing("user.password")
        .missing("user.remember_token")
        .missing("user.two_factor_secret")
        .missing("user.recovery_codes")
        .missing("user.profile")
        .missing("user.address");
    app.get("/login")
        .acting_as(&user)
        .await
        .assert_redirect_to("/dashboard");
    app.delete("/logout")
        .with_cookies_from(&login)
        .await
        .assert_guest()
        .assert_redirect_to("/login");
    app.delete("/logout").await.assert_redirect_to("/login");
    Ok(())
}

#[laravel::test]
async fn failed_attempts_are_limited(app: Application) -> laravel::Result<()> {
    let user = User::factory().with_profile().create().await?;
    for _ in 0..5 {
        app.post("/login")
            .form([("email", user.email.as_str()), ("password", "wrong")])
            .await
            .assert_invalid(&["email"])
            .assert_guest();
    }
    app.post("/login")
        .form([("email", user.email.as_str()), ("password", "password")])
        .await
        .assert_too_many_requests()
        .assert_guest();
    Ok(())
}
```

```rust
// tests/auth/register.rs
use app::models::{Profile, User};
use laravel::testing::prelude::*;
use laravel::{auth::VerificationEmail, mail};

#[laravel::test]
async fn registration_creates_an_unverified_account_and_private_profile(app: Application) -> laravel::Result<()> {
    let mail = mail::fake();
    app.get("/register")
        .await
        .assert_inertia()
        .component("Auth/Register/Create");
    let response = app
        .post("/register")
        .form([
            ("email", "Taylor@Example.com"),
            ("first_name", "  tAYLOR-aNN "),
            ("last_name", "da SILVA"),
            ("password", "lilac fog falls"),
            ("password_confirmation", "lilac fog falls"),
            ("user_id", "92"),
            ("email_verified_at", "2020-01-01"),
            ("address", "not allowed"),
        ])
        .await;
    let user = User::query().with(User::profile).first_or_fail().await?;
    response
        .assert_authenticated_as(&user)
        .assert_redirect_to("/verify-email");
    assert_eq!(user.email, "taylor@example.com");
    assert!(user.email_verified_at.is_none());
    let profile = &user.profile;
    assert_eq!(profile.user_id, user.id);
    assert_eq!(profile.first_name, "Taylor-Ann");
    assert_eq!(profile.last_name, "Da Silva");
    assert!(profile.address.is_none());
    mail.assert_queued_to::<VerificationEmail>(&user.email)
        .assert_queued_times::<VerificationEmail>(1)
        .assert_sent_times::<VerificationEmail>(0);
    app.get("/register")
        .acting_as(&user)
        .await
        .assert_redirect_to("/dashboard");
    Ok(())
}

#[laravel::test]
async fn duplicate_and_invalid_registration_leave_no_partial_profile(app: Application) -> laravel::Result<()> {
    let mail = mail::fake();
    let user = User::factory().with_profile().create().await?;
    app.post("/register")
        .form([
            ("email", user.email.to_uppercase().as_str()),
            ("first_name", "  "),
            ("password", "short"),
            ("password_confirmation", "other"),
        ])
        .await
        .assert_invalid(&["first_name", "last_name", "email", "password", "password_confirmation"])
        .assert_guest();
    assert_eq!(User::query().count().await?, 1);
    assert_eq!(Profile::query().count().await?, 1);
    mail.assert_queued_times::<VerificationEmail>(0)
        .assert_sent_times::<VerificationEmail>(0);
    Ok(())
}
```

```rust
// tests/auth/profile.rs
use app::models::{Profile, User};
use laravel::testing::prelude::*;

#[laravel::test]
async fn profile_changes_are_scoped_to_the_session_user(app: Application) -> laravel::Result<()> {
    let user = User::factory().with_profile().create().await?;
    let other = User::factory().with_profile().create().await?;
    let own = &user.profile;
    let theirs = &other.profile;
    app.get("/settings/profile").await.assert_redirect_to("/login");
    app.get("/settings/profile")
        .acting_as(&user)
        .await
        .assert_inertia()
        .component("Auth/Profile/Edit")
        .equals("profile.id", own.id);
    app.patch("/settings/profile")
        .acting_as(&user)
        .form([("first_name", ""), ("last_name", "")])
        .await
        .assert_invalid(&["first_name", "last_name"]);
    app.patch("/settings/profile")
        .acting_as(&user)
        .form([
            ("first_name", "mARY jANE"),
            ("last_name", "dOE-sMITH"),
            ("address", "12 Main St"),
            ("user_id", other.id.to_string().as_str()),
            ("email", "changed@example.com"),
        ])
        .await
        .assert_redirect_to("/settings/profile");
    let profile = Profile::find_or_fail(own.id).await?;
    assert_eq!(profile.first_name, "Mary Jane");
    assert_eq!(profile.last_name, "Doe-Smith");
    assert_eq!(profile.address.as_deref(), Some("12 Main St"));
    assert_eq!(profile.user_id, user.id);
    assert_eq!(Profile::find_or_fail(theirs.id).await?.first_name, theirs.first_name);
    let updated = User::query().with(User::profile).find_or_fail(user.id).await?;
    assert_eq!(updated.email, user.email);
    app.get("/dashboard")
        .acting_as(&updated)
        .await
        .assert_inertia()
        .equals("user.name", "Mary Jane Doe-Smith")
        .missing("user.profile")
        .missing("profile");
    Ok(())
}
```

## The test database

- Keep `refresh_database()` in `src/testing.rs`. Each test borrows its own numbered copy of the database (`laravel_1`, `laravel_2`, …) and runs in a transaction that's never committed. So tests, and separate `cargo test` processes, run in parallel safely. On PostgreSQL and MySQL, the database user needs permission to create databases.
- The copies are rebuilt when application code changes, including any migration added, edited or removed (`build.rs` reruns when `database/migrations` changes). Changing only tests doesn't rebuild them. To force a rebuild, for example after editing a file a migration reads, `touch src/app.rs` first.
- IDs keep counting between tests, so never assert a fixed id like `1`. Create tables in migrations, never in tests.

## Shared actions and background work

- Exercise shared operations with the models, IDs or collections their callers use. Cover writes, scoping, business failures and rollback (see `actions`). Use direct tests only where visibility allows. A job or command test should never construct an HTTP validation struct.
- Fake mail, notifications, the queue, the HTTP client and storage, and bind each fake to a named variable. Keep your own actions, models and policies real. Test jobs and listeners directly in their own files, as the official skill describes.

## Running tests

- While working, run the changed feature and its callers: `cargo test --test auth` runs the domain, `cargo test --test blog` runs one file, and `cargo test owners_manage` runs the tests whose names match.
- Before opening a PR, run the full suite with `cargo test` (or `cargo nextest run`), plus `cargo fmt --check` and `cargo clippy --all-targets`. A passing feature file doesn't replace the full run.
- Report the database engine the tests ran on, and anything they didn't exercise.
- The test client runs in process, not through a proxy, so it can't reproduce scheme or proxy behaviour. Its redirects come back as `https://` whether or not `trust_proxies` is set, so a test for a missing `trust_proxies` passes either way. To verify it, send a form POST with curl through the real proxy URL and check that the `location` header starts with `https://` (see `security`).
