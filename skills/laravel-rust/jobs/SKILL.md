---
name: jobs
description: "Use when adding or reviewing Laravel Rust queued jobs, events and listeners, queued mail or notifications, or other background work such as exports, imports and outbound webhooks, or when a request is slow because it does work the user doesn't need to wait for."
---

# Jobs

Applies to: `src/jobs/**`, `src/events/**`, `src/listeners/**`, `src/mail/**`, `src/notifications.rs` (or `src/notifications/`) and the schedule in `src/console/mod.rs`.

This builds on the official `queues-and-workflows` skill, which chooses between jobs, workflows, events and in-process tasks, and covers module discovery, the queue tables and workflow determinism. Read `queues.md`, `events.md`, `mail.md` and `notifications.md` in the installed docs for every option.

## What goes on the queue

- Queue work the response doesn't depend on: email, notifications, outbound webhooks, third-party API calls, exports, imports and media processing.
- Send email with `mail::to(&user).queue(..)`, so the provider's latency and failures never reach the response. The email is rendered and encrypted when it's queued. When it must show the data as it is at send time, dispatch a job that loads the data and calls `send`. Use `send_background` only for email you can afford to lose: it isn't retried and doesn't survive a restart.
- Send notifications with `notification::to(&user).queue(..)`, which makes one job for each recipient and channel.

## Where jobs live and what they do

- A job lives in `src/jobs/<name>.rs` and is re-exported from `src/jobs/mod.rs`, with `pub mod jobs;` in `src/lib.rs`. As the official skill warns, a module that isn't declared is silently skipped.
- A job's `handle` calls a domain action in `src/actions/<domain>/<operation>_action.rs`. Pass the reloaded model, IDs, list or other values required by the work. Leave HTTP input types in the HTTP flow. Reuse an existing action in place when its arguments already fit, or extract the shared part (see `actions`).
- Listeners follow the same rule. An event is a struct in `src/events/` deriving `Event`, and a `#[listener]` function in `src/listeners/` handles it by calling an action. A slow listener is `#[listener(queued)]`, and its event also derives `Queueable`.
- A scheduled task dispatches a job or calls an action, as the official skill says, so tests can call it directly.

## The job struct

- Fields hold owned values or models. A model field stores only its key, and the worker reloads the row before `handle` runs. If the row is gone, the job is deleted without running. Add `fail_when_missing_models` when a missing row means something went wrong. Relations aren't stored, so the action loads what it needs.
- Never put secrets in job fields. Pass a model or an ID, and let the action read the secret when it runs.
- Give every job a stable name: `#[job(name = "blogs.publish")]`. The default name is the struct's module path, and a renamed or moved struct can't run the jobs already on the queue. Queued listeners take `name = ".."` too. When a struct gains a field, mark it `#[serde(default)]`; when one is renamed, keep the old name with `#[serde(alias = "..")]`.
- Bound every job:
  - A job is tried once by default, so set `tries` (or `retry_for` for a job that releases itself).
  - Add `backoff` for external services.
  - Set a `timeout` that fits the work; the default is 60 seconds.
  - Add an async `failed` method to record or report a permanent failure.

  A timeout only cancels at an `.await`, so move CPU-bound work into `task::spawn_blocking`.
- Make the work safe to retry. A second run after a partial failure must not duplicate a charge, an email or a row. The action checks the record's state before writing (see the example below), and an external call sends an idempotency key.
- Use `debounce_for` with `debounce_id` when only the latest of several quick dispatches should run, such as reindexing a post after a burst of edits. To stop overlapping runs, use job middleware built on a cache lock. Debouncing, `max_errors` and `queue:restart` all need a shared cache store (`database` or `redis`).

## Dispatching

- The action that makes the change dispatches the job, event, mail or notification: `PublishBlog { blog }.dispatch().await?`. Choose a queue and delay at dispatch with `.on_queue("..")` and `.delay(..)`, or set a default `queue` on the job.
- Inside `db::transaction`, jobs, events, queued listeners, queued mail and notifications wait for the commit, and a rollback discards them. If pushing fails after the commit, the transaction returns the error while the rows stay committed. Retry the dispatch, never the transaction.
- Use `#[listener(at_dispatch)]` only for a listener whose writes must commit or roll back with the transaction, such as reserving stock.

For auth mail, dispatch from the operation that owns the change. In Laravel Rust 0.4, `verification.send_link(user)` already queues `VerificationEmail`. Registration and resend can share `queue_verification_link(verification, &user)`. For a custom reset flow, queue `ResetPasswordEmail` in the reset-link callback. Verify queued delivery and zero synchronous sends. Avoid adding another job around an already queued delivery.

This example publishes a blog from a job, assuming the nullable `published_at` column from `policies`. The action returns early when the blog is already published, so a retry changes nothing:

```rust
// src/actions/publishing/publish_blog_action.rs
use laravel::model::update;

use crate::models::Blog;

pub(crate) async fn publish_blog(mut blog: Blog) -> laravel::Result<Blog> {
    if blog.published_at.is_some() {
        return Ok(blog);
    }

    update!(blog {
        published_at: laravel::now()
    })
    .await?;

    Ok(blog)
}
```

```rust
// src/actions/publishing/mod.rs
mod publish_blog_action;

pub(crate) use publish_blog_action::publish_blog;
```

```rust
// src/jobs/publish_blog.rs
use laravel::queue::{Queueable, job};

use crate::actions::publishing::publish_blog;
use crate::models::Blog;

#[derive(Queueable)]
pub struct PublishBlog {
    pub blog: Blog,
}

#[job(name = "blogs.publish", tries = 3, backoff = [10.seconds(), 1.minutes()], timeout = 1.minutes())]
impl PublishBlog {
    async fn handle(self) -> laravel::Result<()> {
        publish_blog(self.blog).await?;

        Ok(())
    }
}
```

```rust
// src/jobs/mod.rs
mod publish_blog;

pub use publish_blog::PublishBlog;
```

## Testing

- Test the dispatch and the job separately. A queue fake proves a job was pushed, not that it works.
- On the dispatching side, bind `let queue = queue::fake();` to a named variable, run the request or action, and assert with `assert_pushed_where::<T>(|job| ..)`, which also sees `job.delay()` and `job.queue()`. The fake records jobs only after the transaction commits, and round-trips each one through serialization.
- Run the job itself with `app.job(..)`, then assert the outcome (`assert_succeeded`, `assert_released_after`, `assert_failed_with::<E>()`) and the database. A test attempt runs once, without retries or `failed`. Fake mail, notifications and the HTTP client, but keep your own actions real.
- Tests route jobs to the `sync` connection unless the queue is faked, so an HTTP test without a fake runs the job inline.
- Keep job tests in their own file, such as `tests/publish_blog.rs` (see `tests`).

These tests go with the example above:

```rust
// tests/publish_blog.rs
use app::jobs::PublishBlog;
use app::models::Blog;
use laravel::queue;
use laravel::testing::prelude::*;

#[laravel::test]
async fn publishing_a_blog_sets_published_at(app: Application) -> laravel::Result<()> {
    let blog = Blog::factory().create().await?;

    app.job(PublishBlog { blog: blog.clone() }).await.assert_succeeded();

    assert!(Blog::find_or_fail(blog.id).await?.published_at.is_some());
    Ok(())
}

#[laravel::test]
async fn publishing_twice_keeps_the_first_time(app: Application) -> laravel::Result<()> {
    let blog = Blog::factory().create().await?;

    app.job(PublishBlog { blog: blog.clone() }).await.assert_succeeded();
    let first = Blog::find_or_fail(blog.id).await?.published_at;
    app.job(PublishBlog { blog: blog.clone() }).await.assert_succeeded();

    assert_eq!(Blog::find_or_fail(blog.id).await?.published_at, first);
    Ok(())
}

#[laravel::test]
async fn dispatching_waits_for_the_queue(_app: Application) -> laravel::Result<()> {
    let queue = queue::fake();
    let blog = Blog::factory().create().await?;

    PublishBlog { blog }.dispatch().delay(1.hours()).await?;

    queue.assert_pushed_where::<PublishBlog>(|job| job.delay() == 1.hours());
    Ok(())
}
```

## Running workers

- Locally, `npm run dev` runs a queue worker next to the server and restarts it when Rust code changes.
- In production, run at least one `queue:work` under the process manager, and run `queue:restart` on every deploy, because a worker keeps running the binary it started with.
- Inspect permanent failures with `queue:failed`, retry them with `queue:retry <id>` once the cause is fixed, and schedule `queue:flush --hours=..` to prune the table.
