---
name: policies
description: "Use when writing or changing a Laravel Rust policy, deciding who may view, create, update or delete a record, choosing between 403 and 404, letting guests or administrators through, or wiring a policy check into a handler, input struct or page."
---

# Policies

Applies to: `src/http/handlers/<feature>/policy.rs`, `src/policies/**`, and the policy checks in handlers and input structs.

This builds on the official `auth-and-authorization` skill. Read `authorization.md` in the installed docs for the full API, including extra arguments, policies for types other than `User`, and `before` with the ability name.

## Where a policy lives

- A feature's policy lives in its `policy.rs`, with `pub(super)` on the struct and its methods, so only the feature can use it. This is the domain-driven layout the project declares in `AGENTS.md` (see `architecture`). It overrides the placement in `auth-and-authorization` and `database-and-models`, which put the policy in the model file.
- One policy per model, named `<Model>Policy`, on a unit struct.
- A policy that belongs to no model, such as an `AdminPolicy` for a dashboard, lives in `src/policies/` from the start (as the `AGENTS.md` block says), `pub` and re-exported from `src/policies/mod.rs`.
- Move it to `src/policies/<model>.rs` in the change that gives it a second caller: another feature, an API module, a nested resource, a job, a command, or the Inertia middleware's shared props. Declare `pub mod policies;` in `src/lib.rs`, re-export it from `src/policies/mod.rs`, make the struct and its methods `pub`, and update every import. Don't leave a re-export in the feature.
- `#[policy]` treats every function in its block as an ability. Put helpers in a second `impl` block without `#[policy]`.

## Abilities

- Name methods after the action they allow: `view_any`, `view`, `create`, `update`, `delete`, `restore` and `force_delete`. A sub-resource such as `published_posts::store` checks its own ability on the parent's policy, such as `PostPolicy::publish`.
- The user comes first, then the record. Abilities without a record (`create`, `view_any`) take only the user.
- Return `bool`. Return `Access` only to deny with a message or with a 404 (see below).
- Decide from the user, the record and the fields already loaded on it. Compare `user.id == blog.user_id`, never a loaded relation and never a value from input.
- A decision that needs a query makes the method `async` and returns `laravel::Result<bool>` or `laravel::Result<Access>`. The query itself goes through one of the feature's actions (see `architecture`). An `Err` fails the request with a 500, not a denial.

This is the policy `domain-driver make:feature blog/Blog -a` generates. Only the owner may view, update or delete a blog:

```rust
// src/http/handlers/blog/policy.rs
use laravel::auth::policy;

use crate::models::{Blog, User};

pub(super) struct BlogPolicy;

#[policy]
impl BlogPolicy {
    pub(super) fn view(user: &User, blog: &Blog) -> bool {
        user.id == blog.user_id
    }

    pub(super) fn update(user: &User, blog: &Blog) -> bool {
        user.id == blog.user_id
    }

    pub(super) fn delete(user: &User, blog: &Blog) -> bool {
        user.id == blog.user_id
    }
}
```

## 403 or 404

- `false` denies with a 403 and "This action is unauthorized." Use `Access::deny("You do not own this blog.")` when the user needs a different reason. The message is a plain literal.
- When a record's existence is private, such as another team's project or someone's draft, deny with `Access::deny_as_not_found()`, which responds with a 404. `auth-and-authorization` prefers 404 for cross-tenant isolation. Use it on every ability for that record (`view`, `update`, `delete`), so no route gives away that the record exists.
- A missing id is already a 404 from route model binding, and `.scope_bindings()` turns a child of another parent into a 404 (see `handlers`).
- Lists don't use the policy to hide records. The `index` action only reads the actor's own records (see `actions`).

This variant isn't generated. It hides other users' blogs behind a 404:

```rust
// src/http/handlers/blog/policy.rs
use laravel::auth::{Access, policy};

use crate::models::{Blog, User};

pub(super) struct BlogPolicy;

#[policy]
impl BlogPolicy {
    pub(super) fn view(user: &User, blog: &Blog) -> Access {
        Self::owner_only(user, blog)
    }

    pub(super) fn update(user: &User, blog: &Blog) -> Access {
        Self::owner_only(user, blog)
    }

    pub(super) fn delete(user: &User, blog: &Blog) -> Access {
        Self::owner_only(user, blog)
    }
}

impl BlogPolicy {
    fn owner_only(user: &User, blog: &Blog) -> Access {
        if user.id == blog.user_id {
            Access::allow()
        } else {
            Access::deny_as_not_found()
        }
    }
}
```

## Guests and administrators

- A method that takes `&User` denies guests without running. Take `Option<&User>` only for an ability guests may hold, such as viewing a published blog. Its route goes outside the `Authenticate` group, and the handler takes `Auth<User>` instead of `Authenticated<User>`. A guest that the policy denies there gets a 403 error page, not a login redirect or a 401. Only routes inside `Authenticate` turn guests away before the handler runs.
- Administrators get a `before` method instead of an `is_admin` check in every ability:
  - `Some(true)` grants;
  - `None` falls through to the ability;
  - `Some(false)` denies everything, so return it only for a deliberate block, such as a suspended user.

  `before` takes `&User`, so guests skip it. To leave an ability out, such as `force_delete`, take the ability name as a second `&str` argument.
- The role is a column on `User` (`auth-and-authorization` keeps one guard and checks roles in policies). It's set by a command, a seeder or an admin-only form, and never declared on an input struct a user can submit.

This variant isn't generated. Anyone may view a published blog, only verified users may create one, and administrators may do everything. It needs two columns (see `migrations`):

- `table.timestamp("published_at").nullable();` on `blogs`, read as `pub published_at: Option<Timestamp>` on `Blog`;
- `table.boolean("is_admin").default(false);` on `users`, read as `#[default] pub is_admin: bool` on `User`.

The policy:

```rust
// src/http/handlers/blog/policy.rs
use laravel::auth::policy;

use crate::models::{Blog, User};

pub(super) struct BlogPolicy;

#[policy]
impl BlogPolicy {
    fn before(user: &User) -> Option<bool> {
        user.is_admin.then_some(true)
    }

    pub(super) fn view(user: Option<&User>, blog: &Blog) -> bool {
        blog.published_at.is_some() || user.is_some_and(|user| user.id == blog.user_id)
    }

    pub(super) fn create(user: &User) -> bool {
        user.email_verified_at.is_some()
    }

    pub(super) fn update(user: &User, blog: &Blog) -> bool {
        user.id == blog.user_id
    }

    pub(super) fn delete(user: &User, blog: &Blog) -> bool {
        user.id == blog.user_id
    }
}
```

## Wiring a check

| Handler | Check | Written in |
|---|---|---|
| `index` | None by default, because the action scopes the list to the actor. If some signed-in users may not list at all: `user.authorize(BlogPolicy::view_any, ()).await?` | The handler |
| `show`, `edit` | `user.authorize(BlogPolicy::view, &blog).await?` as the first line, or on `Auth<User>` for a guest-visible route | The handler, because a `#[laravel::query]` struct can't authorize |
| `store` | `#[validate(authenticated)]`, or `authorize(BlogPolicy::create)` when not every signed-in user may create | The input struct |
| `update`, `destroy` | `authorize(BlogPolicy::update, route("blog"))`, with one `route("..")` per record the method takes | The input struct |

- The route parameter is the singular of the module name: `route("blog")` for `resource!(blog)`, `route("post")` for `resource!(posts)`.
- Checks happen in handlers and input structs only. Actions trust their caller and never authorize. A job or command acting for a user checks `user.can(..)` before calling the action.
- Being logged in isn't authorization. An `Authenticated<User>` argument doesn't let a user act on another user's record.

With the variant policy above, `store` is gated by `create`, and `show` is open to guests:

```rust
// src/http/handlers/blog/validation/create_validation.rs
use crate::models::Blog;

use super::super::policy::BlogPolicy;

#[laravel::input(fills = Blog)]
#[validate(authorize(BlogPolicy::create))]
pub struct CreateBlog {}
```

```rust
// src/routes/web.rs
route.middleware(Authenticate).group(|route| {
    resource!(blog::{index, store, update, destroy});
});

resource!(blog::{show});
```

## Sharing abilities with the page

The page hides buttons the user can't use, so pass the checked abilities as props. The page reads them as `can: { update: boolean; delete: boolean }`.

This `show` isn't generated. It goes with the guest-visible variant above, and adds `use laravel::auth::Auth;` and `use serde_json::json;` to the handler's imports:

```rust
// src/http/handlers/blog/handler.rs
pub async fn show(auth: Auth<User>, blog: Blog, Query(input): Query<GetBlog>) -> laravel::Result<Page> {
    auth.authorize(BlogPolicy::view, &blog).await?;

    let can = json!({
        "update": auth.can(BlogPolicy::update, &blog).await?,
        "delete": auth.can(BlogPolicy::delete, &blog).await?,
    });
    let blog = get_blog(blog, input).await?;

    Ok(inertia::render("Blog/Show", props! { blog, can }))
}
```

- A hidden button doesn't protect the endpoint. The input struct or handler behind it still authorizes.
- An ability every page needs, such as whether the user may create blogs, is shared from `HandleInertiaRequests::share` with `request.can(BlogPolicy::create, ())`. That's a second caller, so the policy moves to `src/policies/` first.

## Verify

Feature tests (see the official `testing-laravel-rust-apps`) cover every ability:

- the owner gets through;
- another user gets a 403, or a 404 where the record's existence is private, and the denial message where there is one;
- a guest is turned away by `Authenticate` (see `tests`), except on guest-visible abilities, which check a published record (200) and an unpublished one (403);
- an administrator gets through `before`, and an ability that `before` leaves out still applies to them;
- the `can` props match what each of those users may do.
