---
name: actions
description: "Use when creating, refactoring, or reviewing a Laravel Rust action: the async function a handler, job, or command calls to make a business decision and run its queries and writes."
---

# Actions

Applies to: `actions/<op>_action.rs` in a feature-folder handler (see `handlers`), and `src/actions/**`. An action is one business operation, written as a plain async function.

This builds on the "Action functions" section of the official `writing-laravel-rust-apps` skill and on `database-and-models`.

Feature-local actions, one for every handler, are part of the domain-driven layout the project declares in its `AGENTS.md` (see `architecture`). That overrides `writing-laravel-rust-apps`, which keeps actions in `src/actions/` and extracts one only when it's reused or would make a handler noisy. Actions that move out of a feature follow the official skill.

## Where an action lives

- A feature's actions start in its own folder, one file per operation, as `domain-driver make:feature` generates them: `src/http/handlers/blog/actions/create_action.rs` holds `create_blog`. Each handler calls its own action, even when the action only returns the bound model. That's the fixed layer described in `handlers`, and the place the operation's queries go.
  - Name it `{verb}_{noun}`: `create_blog`, `list_blogs`, `get_blog`, `update_blog`, `delete_blog`. The handler imports it by name, so the noun stays in the name.
  - Mark it `pub(in super::super)`, so `actions/mod.rs` can re-export it to the feature with `pub(super) use`. Plain `pub(super)` would hide it from `handler.rs`.
- When a second feature, job or console command needs an action, move it to `src/actions/<domain>.rs` (or `src/actions/<domain>/` as it grows), declare it in `src/actions/mod.rs`, and make it `pub`. The feature's policy moves the same way, to `src/policies/<model>.rs` (see `handlers`). There, the module path already names the domain, so drop the noun: `actions::accounts::register`, `actions::posts::publish`. Checks start with `is_`, `has_` or `can_`.
- Write a plain async function. Don't wrap it in a struct, trait, repository or manager. Its private helpers follow it in the same file, so the file reads top-down.
- Keep functions small. Follow the project's clippy settings, or otherwise keep each function at a cyclomatic complexity of 5 or less. Above that, extract private helpers that run inside the caller's transaction. Extract a helper when its name explains a decision, not to reach a line count.

## Inputs

- A feature-local action takes its handler's validation struct (`input: CreateBlog`), plus the actor and the bound model it works on.
- An action in `src/actions/` never takes an HTTP input struct, so jobs and console commands can call it too. It takes typed values (`&str`, `&Password`, IDs, enums, models), or a struct that derives `Fill` with `#[fills(Model)]` when there are many columns.
- Never take `Request`, `ValidRequest<T>`, `Session`, `Auth<User>` or `Inertia`. Pass the actor (`author: &User`) and parent models explicitly. An action never reads the session user.
- Trust the input struct's `#[transform(..)]` and rules, and the global `TrimStrings`. Don't lowercase, trim or check those values again.
- Don't transform columns the model's hooks transform: names are title-cased, and titles and free text get their first letter uppercased, on every single-model create and update (see "Input transformation" in `models`). Query writes skip hooks: `insert`, `upsert`, `update_values`, and `update!` or `update` on a query. An action that writes these columns that way calls `.title()` or `.upper_first()` on the value itself, or writes through the model instead.
- Owner, tenant and team columns come from the actor or a parent model (`create!(Blog { user: author, ..input })`), never from input. Scope every read to the records the caller may see.

## Database work

- Actions own the queries and writes: `create!`, `update!`, `.delete()`, `Model::query()`, relation loads, counts and locks. There is no repository layer. Use the model's typed columns and scopes. When raw SQL can't be avoided, bind every value.
- Lists are paginated, never an unbounded `get()`. Call `paginate(15)`, which reads `?page` from the request, and return `Paginator<T>` (`laravel::pagination::Paginator`). Give it a deterministic order that ends with a unique column: `order_by(Blog::id.desc())` alone is enough, and a sort on any other column adds `id` as a tie-breaker. Return `paginator.appends(&filters)`, so the page links keep the query struct's filters and sort (`paginate` drops them otherwise). "Never an unbounded `get()`" is an addition to `writing-laravel-rust-apps`, whose `index` example calls `get()`.
- A user-chosen sort arrives as an enum (see `validation`), and the action maps each variant to a column.
- Writes that must succeed together run inside one `db::transaction(async |_| { .. }).await`. Calling it again from inside a transaction creates a savepoint, so an action may wrap its own writes and still join a caller's transaction.
- A policy checks the record as it was loaded. When a write is allowed only in a certain stored state, such as a draft, a status transition or stock left, put that state in the write's condition and turn zero affected rows into a conflict. Keep the policy as well, for the user-facing denial:

  ```rust
  let updated = update!(Note::query().filter(Note::id.eq(note.id)).filter(Note::published_at.is_null()) {
      title: input.title,
      body: input.body,
  })
  .await?;
  laravel::abort_if(updated == 0, 409)?;
  ```

  A query update skips the model's hooks and events. When the model has hooks, lock the row inside a transaction, recheck the state there, and update the instance:

  ```rust
  db::transaction(async |_| {
      let mut note = Note::query()
          .filter(Note::id.eq(note.id))
          .lock_for_update()
          .first_or_fail()
          .await?;
      laravel::abort_if(note.published_at.is_some(), 409)?;
      update!(note {
          title: input.title,
          body: input.body,
      })
      .await?;
      Ok(note)
  })
  .await
  ```

  An instance update writes only the columns that changed, so a stale instance can overwrite a concurrent change to the columns it sets, but never resets the ones it leaves alone.
- The database has the final say on uniqueness. Two concurrent requests can both pass `unique(User::email)`, so turn the unique-index violation into the same field error the rule gives (see the example).
- Side effects that depend on committed writes:
  - Dispatch a queued job or an event. Inside a transaction, both wait for the commit.
  - Use `db::after_commit` for in-memory follow-up work.
  - Queue mail and notifications (`mail::to(&user).queue(..)`) instead of sending them inline, and put external API calls in a job or a service in `src/services/` (see `writing-laravel-rust-apps` and `jobs`).
- Load everything the result needs up front: a `get_*` action is where the show page's eager loads go. Use `with_count` instead of loading a relation just to count it.

## Results and failures

- Return `laravel::Result<T>` with a concrete `T` that fits the caller:
  - If the caller keeps working with the record (logs the user in, redirects to it, passes it to another action), return the model.
  - Lists return `Paginator<T>`. The page receives it as `data` plus `links`, `current_page` and the other paginator fields.
  - If the result goes into a page or JSON, and the model would expose fields that client shouldn't see or lacks the shape the page needs, return a `#[derive(Serialize)]` struct built here (or `paginator.map(..)` for a list). Load every relation it reads first, so building it never queries.
  - Deletes return `()` and checks return `bool`.
- When a business rule fails, return a field error with `invalid!(field => "..")`, or collect several in `InvalidInput`. The user sees these just like validation errors. Any other failure is an HTTP error raised inline in the action: `return Err(laravel::abort_with(409, "This post is already published."));`, or `laravel::abort_if(published, 409)?` when the status alone says enough. Don't define an error type for it.
- Authorization, redirects, flash messages and status codes belong to the caller.

## Feature actions

These are the `blog` feature's actions as `domain-driver make:feature blog/Blog -a` generates them. The owner comes from the actor, and the list only reads the actor's own blogs.

```rust
// src/http/handlers/blog/actions/create_action.rs
use laravel::model::create;

use crate::models::{Blog, User};

use super::super::validation::CreateBlog;

pub(in super::super) async fn create_blog(author: &User, input: CreateBlog) -> laravel::Result<Blog> {
    create!(Blog { user: author, ..input }).await
}
```

```rust
// src/http/handlers/blog/actions/list_action.rs
use laravel::pagination::Paginator;

use crate::models::{Blog, User};

use super::super::validation::ListBlogs;

pub(in super::super) async fn list_blogs(author: &User, filters: ListBlogs) -> laravel::Result<Paginator<Blog>> {
    let blogs = Blog::query()
        .filter(Blog::user_id.eq(author.id))
        .order_by(Blog::id.desc())
        .paginate(15)
        .await?;

    Ok(blogs.appends(&filters))
}
```

With the `BlogSort` field added in `validation`, which isn't generated, the action maps each variant to an order:

```rust
// src/http/handlers/blog/actions/list_action.rs
use laravel::pagination::Paginator;

use crate::models::{Blog, BlogSort, User};

use super::super::validation::ListBlogs;

pub(in super::super) async fn list_blogs(author: &User, filters: ListBlogs) -> laravel::Result<Paginator<Blog>> {
    let blogs = Blog::query().filter(Blog::user_id.eq(author.id));

    let blogs = match filters.sort {
        BlogSort::Newest => blogs.order_by(Blog::id.desc()),
        BlogSort::Oldest => blogs.order_by(Blog::id.asc()),
    };

    Ok(blogs.paginate(15).await?.appends(&filters))
}
```

```rust
// src/http/handlers/blog/actions/update_action.rs
use laravel::model::update;

use crate::models::Blog;

use super::super::validation::UpdateBlog;

pub(in super::super) async fn update_blog(mut blog: Blog, input: UpdateBlog) -> laravel::Result<Blog> {
    update!(blog { ..input }).await?;

    Ok(blog)
}
```

```rust
// src/http/handlers/blog/actions/mod.rs
mod create_action;
mod delete_action;
mod get_action;
mod list_action;
mod update_action;

pub(super) use create_action::create_blog;
pub(super) use delete_action::delete_blog;
pub(super) use get_action::get_blog;
pub(super) use list_action::list_blogs;
pub(super) use update_action::update_blog;
```

## Register action

Register keeps its action in the feature, in `register/actions/register_action.rs`, as `register_user` (see "Login and register" in `handlers`). It creates the user and reports the race that the `unique` rule can't catch as the same field error. Login has no action: `auth.attempt` does its lookup.

```rust
// src/http/handlers/register/actions/register_action.rs
use laravel::db::sqlx;
use laravel::model::create;
use laravel::validation::InvalidInput;

use crate::models::User;

use super::super::validation::Registration;

pub(in super::super) async fn register_user(input: Registration) -> laravel::Result<User> {
    create!(User {
        name: &input.name,
        email: &input.email,
        password: &input.password,
    })
    .await
    .map_err(email_taken)
}

// Two sign-ups can both pass `unique(User::email)`, so the index has the final word...
fn email_taken(error: laravel::Error) -> laravel::Error {
    let constraint = error
        .downcast_ref::<sqlx::Error>()
        .and_then(sqlx::Error::as_database_error)
        .filter(|database| database.is_unique_violation())
        .and_then(|database| database.constraint());

    if constraint != Some("users_email_unique") {
        return error;
    }

    let mut errors = InvalidInput::new();
    errors.add("email", "The email has already been taken.");
    errors.into()
}
```

```rust
// src/http/handlers/register/actions/mod.rs
mod register_action;

pub(super) use register_action::register_user;
```

- `name` arrives trimmed by `TrimStrings`, and `User`'s `creating` hook title-cases it, so `"  jack "` is saved as `"Jack"` without the action doing anything (see `models`).
- `create!` hashes the `Password`, so the plain text never reaches the database.
- The constraint name comes from the skeleton's users migration (`table.string("email").unique()`).
- The message repeats the default message of `Registration`'s `unique` rule, so both failures read the same (see `validation`). If the rule gets a custom `.message("..")`, change this one with it.
- Logging the new user in stays in the handler, because it's session mechanics.

When a second caller needs to create accounts, such as an invitation feature or a console command, the action moves to `src/actions/accounts.rs` as `pub async fn register(name: &str, email: &str, password: &Password)`. It takes typed values instead of `Registration`, because a validation struct is never shared.

## Verify

Feature-local actions are visible only inside their feature, so tests reach them through HTTP requests to the feature's handlers. Shared actions in `src/actions/` can also be called directly from a test where that's simpler (see `tests`). Either way, the tests cover:

- the writes and reads, and the returned type;
- scoping to the actor or parent, including another user's records missing from a list;
- business failures, including the unique-index race;
- rollback of composed writes;
- jobs and events that wait for the commit;
- sort and pagination order.

HTTP feature tests cover authorization and response wiring (see `handlers`).
