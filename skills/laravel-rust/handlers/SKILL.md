---
name: handlers
description: "Use when adding or changing Laravel Rust handlers or routes, building login, register or logout, wiring an input struct and action to an endpoint, or choosing between an Inertia page, a redirect, and a JSON response."
---

# Handlers

Applies to: `src/http/handlers/**`, `src/routes/**`.

This builds on the official `writing-laravel-rust-apps` skill. Before using a framework API the project doesn't already use, read `handlers.md`, `routing.md` and `responses.md` in the installed docs (`.agents/skills/writing-laravel-rust-apps/scripts/docs-path.sh`).

## Handler layout

Check `AGENTS.md` or `CLAUDE.md` for the project's agreed layout, or follow the sibling handlers. Keep the layout the project uses, and don't convert a module just to make a small fix.

| Agreed layout | Shape |
|---|---|
| Feature folder | One folder per resource, as `domain-driver make:feature` generates it: `src/http/handlers/blog/` with `mod.rs`, `handler.rs`, `policy.rs`, `actions/<op>_action.rs` and `validation/<op>_validation.rs`, where `<op>` is `create`, `list`, `get`, `update` or `delete`. Each folder has a `mod.rs` that re-exports its items with `pub(super) use`. |
| Module file | One file, such as `src/http/handlers/stripe_webhook.rs`: its input and query structs at the top, then its handlers. Use it for code that isn't a page, such as a webhook. Login and register are feature folders (see "Login and register" below). |

The feature folder is the domain-driven layout, which the project declares in its `AGENTS.md` (see `architecture`). It overrides the official placement, which keeps input structs in the handler file, the policy in the model file and actions in `src/actions/`. The folder is a fixed layer: every handler has its own validation struct and its own action, even when the struct is still empty or the action only returns the bound model. The struct is where that endpoint's input and authorization go, and the action is where its queries go.

- A feature's policy lives in its `policy.rs`. See `policies` for its abilities, and for when it moves to `src/policies/`.
- The module name is the URL segment: `resource!(blog)` serves `/blog` and `/blog/{blog}`, and the route parameter is the singular of the module name (`resource!(posts)` gives `{post}`, read as `route("post")`). Name it the way the URL should read. Plural reads best for collections (`posts`), and the singular for a single resource (`profile`). Generators keep the name they're given.
- Handlers use only the seven resource verbs: `index`, `create`, `store`, `show`, `edit`, `update` and `destroy`. An operation that fits none of them becomes its own resource, such as `published_posts::store` instead of `posts::publish`.
- Declare every module in its parent `mod.rs`. A feature folder's `mod.rs` re-exports only the handlers (`pub use handler::{destroy, index, show, store, update};`), so routes name `blog::store` in either layout.

## Rules

- A handler does four things:
  - It takes typed arguments: route-bound models, the actor as `Authenticated<User>` (or `Auth<User>` on pages guests can also see), its query struct as `Query<T>`, and its body struct as `Valid<T>` in last place (or `ValidRequest<T>` when it also needs the request).
  - It authorizes.
  - It calls its action.
  - It returns a response.

  Queries, writes (`create!`, `update!`, `.delete()`), relation loads and transactions belong to actions (see `actions`). Handlers never contain them. The only exception is route model binding, where the framework loads the bound model itself. This rule is part of the domain-driven layout: the official `writing-laravel-rust-apps` lets a handler run a model operation directly.
- Never use Axum's `Form`, `Json` or `Query` extractors, because they skip Laravel's error responses. Put `Valid<T>`, `ValidRequest<T>` or `Request` last, since each of them reads the body. If a route fails with "this function can't handle requests", add `#[debug_handler]` to find the argument that's out of place.
- Authorization: `show` and `edit` call `user.authorize(..)` before anything else, because a query struct can't authorize. `update` and `destroy` rely on their input struct's `authorize(..)`. `index` and `store` pass the actor to the action, which scopes the list and sets the owner. See `policies` for the full wiring, guests and 404s.
- A write endpoint calls one write action. That action composes any related writes and returns what the response needs. A read endpoint may call several read actions.
- Pass the actor and parent models to actions explicitly, together with the validated input. Never pass `Request`, `ValidRequest`, `Session`, `Auth` or `Inertia`.
- Session mechanics stay in the handler: `auth.login(&user)`, `auth.logout()` and `inertia.clear_history()`.
- When web and API responses differ, use separate handler modules, with the API ones under `src/http/handlers/api/` and registered from `src/routes/api.rs`. Both reuse the same actions. Don't choose the response type by inspecting headers.
- Never return input structs. Return a model only when every field it serializes is safe for that page or client (private columns are marked `#[serde(skip)]`). Otherwise, return the response shape the action built.

## Routes

- Register web routes in `src/routes/web.rs` and API routes in `src/routes/api.rs`. Prefer `resource!(blog)`, limited to the verbs the module actually has (`resource!(invoices::{index, show})`). Use `.single()` for a resource that has one record per user.
- Put signed-in resources inside `route.middleware(Authenticate).group(..)`, so guests are redirected to the login page before any handler runs. JSON requests, and apps without a `#[laravel::auth::page(login)]` handler, get a 401 instead. Guest-only pages go in a `RedirectIfAuthenticated` group. Add `Throttle::per_minute(5).bucket("register")` to writes that attract abuse.
- Nested resources call `.scope_bindings()`, as in `resource!(photos::comments).scope_bindings()`, so that a child of another parent returns 404. Use the same call on an individual nested route.
- Name each route parameter after its bound model, such as `{blog}` for a `blog: Blog` argument.
- Link and redirect by naming the handler, not a hard-coded path: `redirect!(show, &blog)`, `route!(blog::show, &blog)?`.

## Responses

- **Inertia:** `inertia::render("Blog/Index", props! { blogs })`. The component name is the page's path under `resources/js/pages` without its extension, in the official PascalCase (`Blog/Index` for `resources/js/pages/Blog/Index.tsx`, `BlogPost/Show` for the `blog-post` feature). Pass the actions' results and any enum options the page needs.
- **Web writes:**
  - Redirect with `redirect!(..)` or `Redirect::back()`. After login, use `Redirect::intended(home, ())`, where `home` is the signed-in home page's handler: `welcome::show` until the app has a dashboard.
  - After a user-initiated change succeeds, flash one confirmation before redirecting. Inertia pages use `inertia::flash("toast", ..)?` in the shape the page's flash reader expects (see `frontend`). Template pages use `.with("status", "..")`. Background writes, such as marking a notice as read, need no flash.
- **JSON API:** return `Json(value)` for reads and updates (200), `Created(value)` for synchronous creation (201), `(StatusCode::ACCEPTED, Json(value))` for queued work, and `NoContent` for deletes (204). If the project already has its own envelope, use it instead. Laravel renders 401, 403, 404 and 422 centrally, so don't build them by hand.

## Feature folder example

This is the `blog` feature that `domain-driver make:feature blog/Blog -a` generates. Its structs are shown in `validation`, its actions in `actions`, and its `policy.rs` in `policies`. `BlogPolicy` lets only the owner view, update or delete a blog.

```rust
// src/http/handlers/blog/handler.rs
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::models::{Blog, User};

use super::actions::{create_blog, delete_blog, get_blog, list_blogs, update_blog};
use super::policy::BlogPolicy;
use super::validation::{CreateBlog, DeleteBlog, GetBlog, ListBlogs, UpdateBlog};

pub async fn index(
    Authenticated(user): Authenticated<User>,
    Query(filters): Query<ListBlogs>,
) -> laravel::Result<Page> {
    let blogs = list_blogs(&user, filters).await?;

    Ok(inertia::render("Blog/Index", props! { blogs }))
}

pub async fn show(user: Authenticated<User>, blog: Blog, Query(input): Query<GetBlog>) -> laravel::Result<Page> {
    user.authorize(BlogPolicy::view, &blog).await?;

    let blog = get_blog(blog, input).await?;

    Ok(inertia::render("Blog/Show", props! { blog }))
}

pub async fn store(
    Authenticated(user): Authenticated<User>,
    Valid(input): Valid<CreateBlog>,
) -> laravel::Result<Redirect> {
    let blog = create_blog(&user, input).await?;

    Ok(redirect!(show, &blog))
}

pub async fn update(blog: Blog, Valid(input): Valid<UpdateBlog>) -> laravel::Result<Redirect> {
    let blog = update_blog(blog, input).await?;

    Ok(redirect!(show, &blog))
}

pub async fn destroy(blog: Blog, Valid(input): Valid<DeleteBlog>) -> laravel::Result<Redirect> {
    delete_blog(blog, input).await?;

    Ok(redirect!(index))
}
```

```rust
// src/http/handlers/blog/mod.rs
mod actions;
mod handler;
mod policy;
mod validation;

pub use handler::{destroy, index, show, store, update};
```

```rust
// src/routes/web.rs
use laravel::auth::Authenticate;
use laravel::routing::resource;

use crate::http::handlers::blog;

// Inside `routes`...
route.middleware(Authenticate).group(|route| {
    resource!(blog);
});
```

`update` and `destroy` don't take the user: `Valid<UpdateBlog>` and `Valid<DeleteBlog>` run `BlogPolicy` against the `{blog}` in the URL before the handler starts.

## Login and register

Login and register are feature folders, generated without `-a`:

```text
domain-driver make:feature login/Login
domain-driver make:feature register/Register
```

Ignore two things the generator prints for them. The warning that `src/models/login.rs` doesn't exist is expected, because the user is the existing `User` model. The `resource!(login)` route hint doesn't apply either, because these routes are written by hand (below). If `-a` was passed anyway, delete `src/models/login.rs`, its `mod login;` and `pub use login::{Login, LoginFactory};` lines in `src/models/mod.rs`, and the new `create_logins_table` migration, and do the same for `register`. If that migration has already run anywhere, keep it and add one that drops the table instead (see `migrations`).

The generator writes a resource that a user owns, and auth has no such record. Keep, rewrite or delete its files like this:

| Generated | `login/` | `register/` |
|---|---|---|
| `handler.rs` | Rewrite: `create` (the form), `store` (log in) and `destroy` (log out) | Rewrite: `create` (the form) and `store` |
| `mod.rs` | Rewrite: `mod handler; mod validation;` and `pub use handler::{create, destroy, store};` | Rewrite: drop `mod policy;`, then `pub use handler::{create, store};` |
| `policy.rs` | Delete | Delete |
| `actions/` | Delete the folder | Replace the five actions with `register_action.rs` (see `actions`), and re-export it from `actions/mod.rs` |
| `validation/` | Replace the five structs with `login_validation.rs` (see `validation`), and re-export it from `validation/mod.rs` | Replace them with `register_validation.rs` |
| `pages/<Feature>/Index.tsx`, `Show.tsx` and `types/` | Delete, and add `Create.tsx` (see `frontend`) | The same |
| `pages/<Feature>/components/`, `hooks/` | Keep | Keep |
| `src/http/handlers/mod.rs`, `AGENTS.md` | Keep the generator's changes | Keep |

The files are named after what they do (`login`, `register`), not after the CRUD operations. These are the exceptions to the fixed layer, which the `AGENTS.md` block leaves to the skills:

- Logging in and out is session mechanics, so it stays in the handler. `auth.attempt` looks the user up and checks the password itself, and `auth.logout` clears the session. Login has no action and no policy.
- The form pages render no data, so they have no struct and no action.
- Register writes a user, so it keeps its action.

The struct names follow the official sources: `Login` from `authentication.md`, and `Registration` from the starter kit's `registrations.rs`.

```rust
// src/http/handlers/login/handler.rs
use laravel::auth::Auth;
use laravel::inertia::{self, Inertia, Page, props};
use laravel::prelude::*;
use laravel::rate_limit::{self, Limit};
use laravel::validation::ValidRequest;
use sha2::{Digest, Sha256};

use crate::http::handlers::welcome;
use crate::models::User;

use super::validation::Login;

#[laravel::auth::page(login)]
pub async fn create() -> Page {
    inertia::render("Login/Create", props! {})
}

pub async fn store(auth: Auth<User>, login: ValidRequest<Login>) -> laravel::Result<Redirect> {
    let limit = Limit::per_minute(5);
    // Traces export cache keys as written, so the email goes in hashed...
    let email = hex::encode(Sha256::digest(&login.email));
    let key = format!("login:{email}|{}", login.request().ip());

    rate_limit::check(&key, limit).await??;

    if let Err(error) = auth
        .attempt(&login.email, &login.password)
        .remember(login.remember)
        .await
    {
        rate_limit::hit(&key, limit).await?;
        return Err(error);
    }

    rate_limit::clear(&key).await?;

    Ok(Redirect::intended(welcome::show, ()))
}

pub async fn destroy(auth: Auth<User>, inertia: Inertia) -> laravel::Result<Redirect> {
    auth.logout().await?;

    inertia.clear_history();

    Ok(redirect!(welcome::show))
}
```

- `#[laravel::auth::page(login)]` tells `Authenticate` where to send guests. Without it, guests get a 401.
- `store` follows `authentication.md`. It counts only failed attempts, keyed by email and IP, and a sixth failure within a minute gets a 429. `Login`'s `#[transform(lowercase)]` has already lowercased the email. The key holds a SHA-256 hash of it, because traces export cache keys as written (see `security`). Hashing is an addition to `authentication.md`, whose key holds the plain email. It needs `cargo add sha2 hex`, the crates `authentication.md` uses for API tokens. `attempt` regenerates the session and puts the "These credentials do not match our records." error on `email`.
- `destroy` is the logout. `inertia.clear_history()` only takes effect with history encryption, which the skeleton leaves off. Turn it on so the back button can't show signed-in pages after a logout:

  ```rust
  // src/http/middleware/handle_inertia_requests.rs, inside impl inertia::Middleware
  fn configure(&self, config: inertia::Config) -> inertia::Config {
      config.encrypt_history(true)
  }
  ```
- Every redirect goes to `welcome::show` until the app has a dashboard. Once it does, mark the dashboard `#[laravel::auth::page(home)]` and redirect there. `RedirectIfAuthenticated` already sends signed-in users to the home page, or to `/` without one.

```rust
// src/http/handlers/register/handler.rs
use laravel::auth::Auth;
use laravel::inertia::{self, Page, props};
use laravel::prelude::*;

use crate::http::handlers::welcome;
use crate::models::User;

use super::actions::register_user;
use super::validation::Registration;

pub async fn create() -> Page {
    inertia::render("Register/Create", props! {})
}

pub async fn store(auth: Auth<User>, Valid(input): Valid<Registration>) -> laravel::Result<Redirect> {
    let user = register_user(input).await?;

    auth.login(&user).await?;

    Ok(redirect!(welcome::show))
}
```

```rust
// src/http/handlers/register/mod.rs
mod actions;
mod handler;
mod validation;

pub use handler::{create, store};
```

If the app is served through a local TLS proxy (an `https://….test` `APP_URL` from Herd, Valet or Caddy), add `middleware.trust_proxies(["127.0.0.1", "::1"]);` to `src/app.rs`. Otherwise every login, register and logout redirect points at `http://`, the browser silently blocks it, and the form seems stuck until a reload (see `security`).

The forms go in a `RedirectIfAuthenticated` group, and logout goes in the `Authenticate` group as `DELETE /logout`. Register's `POST` gets a `Throttle`, because every request to it creates an account:

```rust
// src/routes/web.rs
use laravel::auth::{Authenticate, RedirectIfAuthenticated};
use laravel::http::middleware::{PreventRequestForgery, Throttle};
use laravel::prelude::*;

use crate::http::handlers::{login, register, welcome};

pub fn routes(route: &mut Router) {
    route.get("/", welcome::show);

    route.middleware(RedirectIfAuthenticated).group(|route| {
        route.get("/login", login::create);
        route.post("/login", login::store);
        route.get("/register", register::create);
        route
            .post("/register", register::store)
            .middleware(Throttle::per_minute(5).bucket("register"));
    });

    route.middleware(Authenticate).group(|route| {
        route.delete("/logout", login::destroy);
    });

    route
        .fallback(async || laravel::abort(404))
        .without_middleware::<PreventRequestForgery>();
}
```

## Verify

Feature tests (`#[laravel::test]`) cover:

- **Routes:** `laravel route:list` lists the module's verbs, and scoped bindings reject a child of another parent with a 404.
- **Access:** guests are turned away (see `tests`), another user gets 403 on `show`, `update` and `destroy` (or 404 where a record's existence is private) and doesn't see the record in `index`, and the owner gets through.
- **Web:** the Inertia component and props (`.has_count("blogs.data", n)` for a paginated list), redirects, errors with old input after a failed form, and flash only where intended.
- **API:** status codes, private fields left out, 422 JSON errors, and an empty 204 body.
