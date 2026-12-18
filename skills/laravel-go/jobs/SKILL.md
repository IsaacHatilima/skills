---
name: jobs
description: "Use when adding Laravel Go queued jobs, retryable side effects, events, listeners, scheduled tasks or durable workflows."
---

# Laravel Go jobs and workflows

Applies to: `jobs/`, `events/`, `listeners/`, `commands/`, `workflows/`, `bootstrap/app.go` and domain actions dispatching work.

Pair with `queues-and-workflows` and check the installed `queues.md`, `events.md`, `workflows.md` or `scheduling.md` for the mechanism in use.

## Pick the smallest mechanism that meets the delivery requirement

| Requirement | Mechanism |
|---|---|
| Finish before responding | Call the action directly |
| Retry independently of the HTTP request | Dispatch a queued job and verify the configured connection and worker |
| Several consumers respond to one domain fact | Dispatch an event and register listeners |
| Resume after a delay, callback or long sequence of steps | Use a durable workflow |
| Run periodically | Schedule a job or action from `commands/schedule.go` |
| Best-effort work that can be lost on restart | Consider `r.Background` with the task's own context |

## Keep the worker small

Generate a job with `laravel make:job ExportPosts` or `go run . make:job ExportPosts`. Confirm a value of the job type is in `jobs.All` and `bootstrap.Options` registers it. The exported fields must survive serialization. Use a stable ID for the export request. The worker reloads its owner, scope and status through the action. Use `queue:"model"` only when automatic reload and the framework's missing-model behaviour fit the task.

For example, given a shared `actions.ExportPosts(ctx, exportID)` operation, `jobs/export_posts.go` imports `context` and the application's `actions` package.

```go
type ExportPosts struct {
	ExportID int64
}

func (j ExportPosts) Handle(ctx context.Context) error {
	return actions.ExportPosts(ctx, j.ExportID)
}
```

The action owns business rules, queries and writes. Keep the job free of request types, open connections, secrets and whole object graphs. If a dispatching action would import a job that imports the same actions package, split the dependency at the business event. The action emits an event, a registered listener dispatches the job, and the worker calls the shared operation.

## Delivery, retries and registration

- Dispatch using `_, err := queue.Dispatch(ctx, jobs.ExportPosts{ExportID: id})` and handle the error. Inside `db.Transaction` use the callback's context. The framework defers the push until the outer commit and discards it on rollback. A failed push after commit leaves the record committed. Plan a way to reconcile pending exports.
- Recheck ownership and permissions that may have changed since enqueueing. Use the export ID to prevent duplicate work, including two workers running at once. Claim pending work atomically and make retries safe after a crash between storage and marking completion. Use a stable provider idempotency key when available.
- Separate a permanent rejection from a temporary failure. Return retryable errors to the worker. Set deadlines and retries to fit the external service and the queue's retry timing. Use the worker context and `date.Now(ctx)` for ordinary jobs.
- Register listeners in `listeners.All`, commands in `commands.All` and schedules through the app's schedule hook. Verify the registration reaches `bootstrap.Options`. For a database-backed workflow check `workflows.All`, the workflow registration and `workflow.CreateTables`. Keep workflow replay deterministic by putting reads, time-dependent decisions and side effects inside recorded steps. Use workflow waits or sleeps to suspend work.
- Check dispatch with `queuetest.New(client)` before sending the request. Check the job separately with `client.Attempt`, including the already-completed case. Test the underlying scheduled operation directly.
