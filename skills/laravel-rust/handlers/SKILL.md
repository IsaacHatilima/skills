---
name: handlers
description: "Use when adding or changing Laravel Rust handlers or routes, building login, register or logout, wiring an input struct and action to an endpoint, or choosing between an Inertia page, a redirect, and a JSON response."
---

# Handlers

Applies to: `src/http/handlers/**`, `src/routes/**`.

This builds on the official `writing-laravel-rust-apps` skill. Before using a framework API the project doesn't already use, read `handlers.md`, `routing.md` and `responses.md` in the installed docs (`.agents/skills/writing-laravel-rust-apps/scripts/docs-path.sh`).

## Handler layout

- Put one responsibility in `src/http/handlers/<domain>/<responsibility>.rs`. Pair `create` with `store` for a form and `edit` with `update` for settings. Keep login and logout in separate modules. Use `mod.rs` for module declarations such as `pub mod login;` and `pub mod logout;`. See `architecture` for the three parallel domain directories.
- Use resource verbs `index`, `create`, `store`, `show`, `edit`, `update` and `destroy`. Give operations outside those verbs their own focused module, such as `enable_two_factor::store` and `disable_two_factor::destroy`.
- Import the input from `crate::http::validations::<domain>`, the action from `crate::actions::<domain>` and any model policy from `crate::models`. Follow existing project conventions for standalone endpoints like `dashboard.rs`.

## Rules

- Take typed arguments such as route-bound models, `Authenticated<User>` for the signed-in actor, `Auth<User>` for the auth service, `Query(filters): Query<T>` for a query and `Valid(input): Valid<T>` for a body.
- **Borrow the inner input as one argument.** Pass `&input` or `&filters` to the HTTP action, even for one field. Keep actor, bound model and required services separate. With `ValidRequest<T>`, call `into_parts()` to extract only the extra context needed, such as `request.ip()`. Keep the request and session in the handler.
- Put application queries, writes, transaction boundaries, verification and reset mail dispatch in actions. A handler can render a loaded model, invoke a framework session operation or use validated session-only input directly. Skip empty validations and actions that would simply return their arguments.
- Never use Axum's `Form`, `Json` or `Query` extractors, because they skip Laravel's error responses. Put `Valid<T>`, `ValidRequest<T>` or `Request` last, since each of them reads the body. If a route fails with "this function can't handle requests", add `#[debug_handler]` to find the argument that's out of place.
- Authorize reads such as `show` and `edit` before using the record. For writes, use the body struct's authorization when there is one. On an input-free delete, authorize the record in `destroy`. See `policies`.
- Call one action for a business write. It handles related writes and side effects together. A read endpoint can combine results from several read actions.
- Session mechanics stay in the handler: `auth.login(&user)`, `auth.logout()` and `inertia.clear_history()`.
- When web and API responses differ, use separate handler modules, with the API ones under `src/http/handlers/api/` and registered from `src/routes/api.rs`. Share the underlying operations using the values their callers need (see `actions`). Don't choose the response type by inspecting headers.
- Never return input structs. Return a model only when every field it serializes is safe for that page or client (private columns are marked `#[serde(skip)]`). Otherwise, return the response shape the action built.

## Routes

- Register web routes in `src/routes/web.rs` and API routes in `src/routes/api.rs`. Import the resource module first, for example `use crate::http::handlers::publishing::blog;`, then use `resource!(blog)` limited to its actual verbs. `resource!(publishing::blog)` would introduce a parent resource. Use explicit routes for custom paths. Use `.single()` for a resource that has one record per user.
- Put signed-in resources inside `route.middleware(Authenticate).group(..)`, so guests are redirected to the login page before any handler runs. JSON requests, and apps without a `#[laravel::auth::page(login)]` handler, get a 401 instead. Guest-only pages go in a `RedirectIfAuthenticated` group. Give sensitive writes their own throttle buckets, such as `Throttle::per_minute(5).bucket("register")` for registration.
- Nested resources call `.scope_bindings()`, as in `resource!(photos::comments).scope_bindings()`, so that a child of another parent returns 404. Use the same call on an individual nested route.
- Name each route parameter after its bound model, such as `{blog}` for a `blog: Blog` argument.
- Link and redirect by naming the handler, not a hard-coded path: `redirect!(show, &blog)`, `route!(blog::show, &blog)?`.

## Responses

- **Inertia:** `inertia::render("Blog/Index", props! { blogs, sorts })`. The component name is the page's path under `resources/js/pages` without its extension, in the official PascalCase (`Blog/Index` for `resources/js/pages/Blog/Index.tsx`, `BlogPost/Show` for the `blog-post` feature). Pass the actions' results and any enum options the page needs.
- **Web writes:**
  - Redirect with `redirect!(..)` or `Redirect::back()`. After login, use `Redirect::intended(dashboard::show, ())` with the app’s actual home handler.
  - Flash feedback in the shape the app already consumes (see `frontend`). For instance, `redirect!(edit).with("status", "Profile saved.")` when middleware shares `status`. Use `inertia::flash("toast", ..)?` for a reader of Inertia flash data. Choose one delivery path.
- **JSON API:** return `Json(value)` for reads and updates (200), `Created(value)` for synchronous creation (201), `(StatusCode::ACCEPTED, Json(value))` for queued work, and `NoContent` for deletes (204). If the project already has its own envelope, use it instead. Laravel renders 401, 403, 404 and 422 centrally, so don't build them by hand.

## Registration, login and logout

The auth domain uses individual handler files and explicit routes. These examples assume a dashboard, email verification, a profile and optional two-factor login. Keep the steps the app supports. The validation and action examples are in `validation` and `actions`.

```rust
// src/http/handlers/auth/register.rs
use laravel::auth::{Auth, EmailVerification};
use laravel::inertia::{self, Page};
use laravel::prelude::*;

use super::verification_notice;
use crate::actions::auth::register_user;
use crate::http::validations::auth::Registration;
use crate::models::User;

pub async fn create() -> Page {
    inertia::render("Auth/Register/Create", ())
}

pub async fn store(
    auth: Auth<User>,
    verification: EmailVerification<User>,
    Valid(input): Valid<Registration>,
) -> laravel::Result<Redirect> {
    let user = register_user(&verification, &input).await?;
    auth.login(&user).await?;
    Ok(redirect!(verification_notice::create))
}
```

`register_user` owns the user and profile writes and queues verification. The handler owns the authenticated session and redirect. The notice page is outside the verified-only group so the new user can reach it.

```rust
// src/http/handlers/auth/login.rs
use laravel::auth::Auth;
use laravel::inertia::{self, Page};
use laravel::prelude::*;
use laravel::validation::ValidRequest;

use super::two_factor_challenge;
use crate::actions::auth::{PendingLogin, verify_login};
use crate::http::handlers::dashboard;
use crate::http::validations::auth::Login;
use crate::models::User;

#[laravel::auth::page(login)]
pub async fn create(session: Session) -> Page {
    session.forget("pending_login");
    inertia::render("Auth/Login/Create", ())
}

pub async fn store(auth: Auth<User>, session: Session, login: ValidRequest<Login>) -> laravel::Result<Redirect> {
    let (input, request) = login.into_parts();
    let user = verify_login(&auth, request.ip(), &input).await?;
    if user.two_factor_secret.is_some() {
        session.regenerate()?;
        session.put("pending_login", PendingLogin::new(&user, &input));
        return Ok(redirect!(two_factor_challenge::create));
    }
    session.forget("pending_login");
    auth.login(&user).remember(input.remember).await?;
    Ok(Redirect::intended(dashboard::show, ()))
}
```

`verify_login` checks credentials and rate limits. With a second factor, store only the pending sign-in state until the challenge succeeds. The action borrows `input` so the handler can still read `input.remember`.

```rust
// src/http/handlers/auth/logout.rs
use laravel::auth::Auth;
use laravel::inertia::Inertia;
use laravel::prelude::*;

use super::login;
use crate::models::User;

pub async fn destroy(auth: Auth<User>, inertia: Inertia) -> laravel::Result<Redirect> {
    auth.logout().await?;
    inertia.clear_history();
    Ok(redirect!(login::create))
}
```

Mark the login page with `#[laravel::auth::page(login)]` and the signed-in home handler with `#[laravel::auth::page(home)]`. Enable `config.encrypt_history(true)` in the Inertia middleware for `clear_history()` to take effect.

## Profile and session-only forms

When the project's session provider already loads the profile, reuse it for both page rendering and updates (see `models`).

```rust
// src/http/handlers/auth/profile.rs
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::actions::auth::update_profile;
use crate::http::validations::auth::UpdateProfile;
use crate::models::User;

pub async fn edit(user: Authenticated<User>) -> Page {
    inertia::render("Auth/Profile/Edit", props! { profile => &*user.profile })
}

pub async fn update(
    Authenticated(mut user): Authenticated<User>,
    Valid(input): Valid<UpdateProfile>,
) -> laravel::Result<Redirect> {
    update_profile(&mut user.profile, &input).await?;
    Ok(redirect!(edit).with("status", "Profile saved."))
}
```

For password confirmation, `current_password` on `ConfirmPassword` performs the check (see `validation`). A `store(session: Session, _: Valid<ConfirmPassword>)` handler can then set the session expiry and redirect. Put the repeated expiry guard in `src/http/middleware/password_confirmation.rs` and apply it once to the sensitive routes. Keep the confirmation form and its submission outside that group.

```rust
// src/routes/web.rs (selected routes inside the routes function)
route.middleware(RedirectIfAuthenticated).group(|route| {
    route.get("/login", auth::login::create);
    route.post("/login", auth::login::store);
    route.get("/register", auth::register::create);
    route
        .post("/register", auth::register::store)
        .middleware(Throttle::per_minute(5).bucket("register"));
});

route.middleware(Authenticate).group(|route| {
    route.delete("/logout", auth::logout::destroy);
    route.get("/verify-email", auth::verification_notice::create);
    route
        .get("/verify-email/{id}/{hash}", auth::verify_email::show)
        .middleware(Throttle::per_minute(6).bucket("verification-verify"));

    route.middleware(RequireVerifiedEmail).group(|route| {
        route.get("/settings/profile", auth::profile::edit);
        route.patch("/settings/profile", auth::profile::update);
        route.get("/confirm-password", auth::confirm_password::create);
        route
            .post("/confirm-password", auth::confirm_password::store)
            .middleware(Throttle::per_minute(5).bucket("confirm-password"));
        route.middleware(require_password_confirmation).group(|route| {
            route.get("/settings/two-factor-authentication", auth::two_factor::edit);
            route
                .post("/settings/two-factor-authentication", auth::enable_two_factor::store)
                .middleware(Throttle::per_minute(5).bucket("enable-two-factor"));
            route
                .delete("/settings/two-factor-authentication", auth::disable_two_factor::destroy)
                .middleware(Throttle::per_minute(5).bucket("disable-two-factor"));
        });
    });
});
```

Import `auth` from `crate::http::handlers` and `require_password_confirmation` from `crate::http::middleware`. Register the dashboard and any guest challenge routes separately. For local TLS proxies, check trusted proxy configuration so redirects keep the correct scheme (see `security`).

## Resource example

In `src/http/handlers/publishing/mod.rs` declare `pub mod blog;`. A read with filters passes the query struct to the action. The show page already has its bound record. Delete has no form fields and checks its policy directly.

```rust
// src/http/handlers/publishing/blog.rs
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::actions::publishing::{create_blog, delete_blog, list_blogs, update_blog};
use crate::http::validations::publishing::{CreateBlog, ListBlogs, UpdateBlog};
use crate::models::{Blog, BlogPolicy, BlogSort, User};

pub async fn index(
    Authenticated(user): Authenticated<User>,
    Query(filters): Query<ListBlogs>,
) -> laravel::Result<Page> {
    let blogs = list_blogs(&user, &filters).await?;
    let sorts = BlogSort::options();
    Ok(inertia::render("Blog/Index", props! { blogs, sorts }))
}

pub async fn show(user: Authenticated<User>, blog: Blog) -> laravel::Result<Page> {
    user.authorize(BlogPolicy::view, &blog).await?;
    Ok(inertia::render("Blog/Show", props! { blog }))
}

pub async fn store(
    Authenticated(user): Authenticated<User>,
    Valid(input): Valid<CreateBlog>,
) -> laravel::Result<Redirect> {
    let blog = create_blog(&user, &input).await?;
    Ok(redirect!(show, &blog))
}

pub async fn update(mut blog: Blog, Valid(input): Valid<UpdateBlog>) -> laravel::Result<Redirect> {
    update_blog(&mut blog, &input).await?;
    Ok(redirect!(show, &blog))
}

pub async fn destroy(user: Authenticated<User>, blog: Blog) -> laravel::Result<Redirect> {
    user.authorize(BlogPolicy::delete, &blog).await?;
    delete_blog(blog).await?;
    Ok(redirect!(index))
}
```

```rust
// src/routes/web.rs
use laravel::auth::Authenticate;
use laravel::routing::resource;

use crate::http::handlers::publishing::blog;

// Inside routes
route.middleware(Authenticate).group(|route| {
    resource!(blog::{index, show, store, update, destroy});
});
```

## Verify

Feature tests (`#[laravel::test]`) cover:

- **Routes:** `laravel route:list` lists the module's verbs, and scoped bindings reject a child of another parent with a 404.
- **Access:** guests are turned away (see `tests`), another user gets 403 on `show`, `update` and `destroy` (or 404 where a record's existence is private) and doesn't see the record in `index`, and the owner gets through.
- **Web:** the Inertia component and props (`.has_count("blogs.data", n)` for a paginated list), redirects, errors with old input after a failed form, and flash only where intended.
- **API:** status codes, private fields left out, 422 JSON errors, and an empty 204 body.
