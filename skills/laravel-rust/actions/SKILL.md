---
name: actions
description: "Use when creating or reviewing Laravel Rust actions, deciding what a handler, job or command passes to an operation, mapping validated input to columns, or coordinating queries, transactions and side effects."
---

# Actions

Applies to: `src/actions/<domain>/<operation>_action.rs` and its callers. Use the official `writing-laravel-rust-apps` and `database-and-models` skills for the installed APIs. Follow `architecture` for placement. The caller determines the signature, including for actions under `src/actions/` that serve a single HTTP form.

## Choose the input by caller

An action is a plain async function for one operation. Put it in the domain from its first caller, with `pub(crate)` visibility and a re-export in that domain's `mod.rs`. Keep private helpers in the same file. A handler that only renders loaded data or updates session state needs no action.

| Caller | Action arguments | Example |
|---|---|---|
| One HTTP form or query | Borrow the complete validated input or filters, even for one field | `request_password_reset(&passwords, &input)` |
| HTTP operation with independent context | Pass the actor, bound model, service, IP or other trusted context separately, then the input | `update_profile(&mut user.profile, &input)`, `verify_login(&auth, request.ip(), &input)` |
| Operation without a submitted payload | Pass just the model or route value and any required service | `delete_blog(blog)`, `reset_link_is_valid(&passwords, &token)` |
| Shared operation, job or command | Take the actual domain values, such as a model, ID, array, slice, list or domain struct | `queue_verification_link(verification, &user)`, `publish_many(&posts)` |

- **Keep the form intact.** Use `input: &Registration`, `input: &UpdateProfile` or `filters: &ListBlogs`. Never split a validated form into positional field arguments. Avoid a second struct that just copies the validation type.
- The handler unwraps `Valid<T>`, `ValidRequest<T>` or `Query<T>`. Keep request wrappers, `Request`, `Session`, redirects and Inertia out of the action. Pass a service such as `&Auth<User>` when the operation uses its API. Pass the actor directly when the operation needs the user.
- When a second caller needs only part of an operation, share that part. Registration and resend both queue a verification link using the same service and user. Only registration takes `&Registration`. Never manufacture a form for a job.
- **Map each writable column by name inside the action.** Do not use `fills = Model`, `Fill` or `..input` to persist request data. Set ownership from the actor or parent. Leave confirmation fields, flags used only for the session and privileged columns out of the mapping. Preserve missing versus null for partial updates.
- Trust the validation rules, `#[transform(..)]` and global trimming. Model hooks handle stored casing on instance writes. Query writes skip hooks, so apply any required transformation there or write through the model (see `models`).
- Use small private helpers for decisions or repeated work. Follow the project's Clippy settings. Avoid repositories and wrapper types around a single function.

## Database work

- Actions own application queries and writes, including `create!`, `update!`, `.delete()`, relation loads, counts and locks. Use typed columns and scopes. Bind every value in raw SQL.
- Paginate lists with `paginate(15)`. It reads `?page` and returns `laravel::pagination::Paginator<T>`. Use a deterministic order ending with a unique column. Add `id` as a tie-breaker when the chosen column is not unique. Return `paginator.appends(filters)` to preserve the borrowed query struct's filters and sort in page links.
- A user-chosen sort arrives as an enum (see `validation`), and the action maps each variant to a column.
- Writes that must succeed together run inside one `db::transaction(async |_| { .. }).await`. Calling it again from inside a transaction creates a savepoint, so an action may wrap its own writes and still join a caller's transaction.
- A policy checks the record as it was loaded. When a write is allowed only in a certain stored state, such as a draft, a status transition or stock left, put that state in the write's condition and turn zero affected rows into a conflict. Keep the policy as well, for the user-facing denial:

  ```rust
  let updated = update!(Note::query().filter(Note::id.eq(note.id)).filter(Note::published_at.is_null()) {
      title: &input.title,
      body: &input.body,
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
          title: &input.title,
          body: &input.body,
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
- Load everything the result needs up front: reuse already-loaded data and load any additional relations in the read action. Use `with_count` instead of loading a relation just to count it.

## Results and failures

- Return `laravel::Result<T>` with a concrete `T` that fits the caller:
  - If the caller keeps working with the record (logs the user in, redirects to it, passes it to another action), return the model.
  - Lists return `Paginator<T>`. The page receives it as `data` plus `links`, `current_page` and the other paginator fields.
  - If the result goes into a page or JSON, and the model would expose fields that client shouldn't see or lacks the shape the page needs, return a `#[derive(Serialize)]` struct built here (or `paginator.map(..)` for a list). Load every relation it reads first, so building it never queries.
  - Deletes return `()` and checks return `bool`.
- For a business failure the user can correct, return `invalid!(field => "..")` or collect several errors in `InvalidInput`. For a state conflict, an HTTP action can use `laravel::abort_if(published, 409)?`. Propagate unexpected errors with `?`.
- Keep permission checks, session changes, redirects, flash messages and response construction in the calling layer.

## Registration

This example assumes a separate profile, email verification and a unique email index. The handler passes `register_user(&verification, &input)` and logs the returned user in (see `handlers`). The same validated form supplies two explicit writes. Only the new user supplies the profile's owner.

```rust
// src/actions/auth/register_action.rs
use laravel::auth::EmailVerification;
use laravel::db;
use laravel::model::create;
use laravel::validation::InvalidInput;

use super::queue_verification_link;
use crate::http::validations::auth::Registration;
use crate::models::{Profile, User};

pub(crate) async fn register_user(
    verification: &EmailVerification<User>,
    input: &Registration,
) -> laravel::Result<User> {
    db::transaction(async |_| {
        let user = create!(User {
            email: &input.email,
            password: &input.password,
        })
        .await
        .map_err(email_taken)?;

        create!(Profile {
            user: &user,
            first_name: &input.first_name,
            last_name: &input.last_name,
        })
        .await?;

        queue_verification_link(verification, &user).await?;

        Ok(user)
    })
    .await
}

fn email_taken(error: laravel::Error) -> laravel::Error {
    if !db::is_unique_violation(&error) {
        return error;
    }
    let mut errors = InvalidInput::new();
    errors.add("email", "The email has already been taken.");
    errors.into()
}
```

- `Registration` checks `unique(User::email)` before the handler runs. The database can still reject a concurrent insert. Translate that race on the user insert to the same field error. Here email is the only user-supplied unique key. If several constraints can fail, distinguish the email constraint before mapping the error. Propagate unrelated errors.
- `password_confirmation` only validates the password. The model accepts the typed `Password` for hashing. Profile hooks title-case the names.

## A shared operation

Registration and resend both have a verification service and a user. This action needs only those two arguments. In Laravel Rust 0.4, `send_link` queues the email (see `jobs`).

```rust
// src/actions/auth/queue_verification_link_action.rs
use laravel::auth::{EmailVerification, MustVerifyEmail};

use crate::models::User;

pub(crate) async fn queue_verification_link(
    verification: &EmailVerification<User>,
    user: &User,
) -> laravel::Result<bool> {
    if user.has_verified_email() {
        return Ok(false);
    }

    verification.send_link(user).await?;
    Ok(true)
}
```

## Updating an existing record

Use the authorized, loaded model. Return `()` when the caller only redirects.

```rust
// src/actions/auth/update_profile_action.rs
use laravel::model::update;

use crate::http::validations::auth::UpdateProfile;
use crate::models::Profile;

pub(crate) async fn update_profile(profile: &mut Profile, input: &UpdateProfile) -> laravel::Result<()> {
    update!(profile {
        first_name: &input.first_name,
        last_name: &input.last_name,
        address: &input.address,
    })
    .await?;
    Ok(())
}
```

## Login

When the operation needs a framework service and the client IP, the handler extracts both and passes the validated form as one argument. The action verifies credentials and rate-limits attempts. Session login and any pending second factor stay in the handler. This example uses the project's `sha2` and `hex` dependencies.

```rust
// src/actions/auth/login_action.rs
use std::net::IpAddr;

use laravel::auth::Auth;
use laravel::rate_limit::{self, Limit};
use laravel::validation::invalid;
use sha2::{Digest, Sha256};

use crate::http::validations::auth::Login;
use crate::models::User;

pub(crate) async fn verify_login(auth: &Auth<User>, ip: IpAddr, input: &Login) -> laravel::Result<User> {
    let email = hex::encode(Sha256::digest(&input.email));
    let key = format!("login:{email}|{ip}");
    rate_limit::attempt(&key, Limit::per_minute(5)).await??;

    let Some(user) = auth.validate(&input.email, &input.password).await? else {
        invalid!(email => "These credentials do not match our records.");
    };
    rate_limit::clear(&key).await?;
    Ok(user)
}
```

```rust
// src/actions/auth/mod.rs (relevant entries)
mod login_action;
mod queue_verification_link_action;
mod register_action;
mod update_profile_action;

pub(crate) use login_action::verify_login;
pub(crate) use queue_verification_link_action::queue_verification_link;
pub(crate) use register_action::register_user;
pub(crate) use update_profile_action::update_profile;
```

## Resource operations

The `publishing` domain illustrates owner-scoped reads and writes for the `blog` resource (see `handlers` and `validation`). Re-export each function from `src/actions/publishing/mod.rs` as above.

```rust
// src/actions/publishing/create_blog_action.rs
use laravel::model::create;

use crate::http::validations::publishing::CreateBlog;
use crate::models::{Blog, User};

pub(crate) async fn create_blog(author: &User, input: &CreateBlog) -> laravel::Result<Blog> {
    create!(Blog {
        user: author,
        title: &input.title,
    })
    .await
}
```

```rust
// src/actions/publishing/update_blog_action.rs
use laravel::model::update;

use crate::http::validations::publishing::UpdateBlog;
use crate::models::Blog;

pub(crate) async fn update_blog(blog: &mut Blog, input: &UpdateBlog) -> laravel::Result<()> {
    update!(blog { title: &input.title }).await?;
    Ok(())
}
```

```rust
// src/actions/publishing/list_blogs_action.rs
use laravel::pagination::Paginator;

use crate::http::validations::publishing::ListBlogs;
use crate::models::{Blog, BlogSort, User};

pub(crate) async fn list_blogs(author: &User, filters: &ListBlogs) -> laravel::Result<Paginator<Blog>> {
    let blogs = Blog::query().filter(Blog::user_id.eq(author.id));
    let blogs = match filters.sort {
        BlogSort::Newest => blogs.order_by(Blog::id.desc()),
        BlogSort::Oldest => blogs.order_by(Blog::id.asc()),
    };

    Ok(blogs.paginate(15).await?.appends(filters))
}
```

```rust
// src/actions/publishing/delete_blog_action.rs
use crate::models::Blog;

pub(crate) async fn delete_blog(blog: Blog) -> laravel::Result<()> {
    blog.delete().await
}
```

## Verify

Exercise HTTP operations through their handlers. Cover actual column values, ignored privileged fields, actor scoping, ordering and pagination, business failures, rollback and queued effects. Test shared work directly where visibility permits (see `tests`).
