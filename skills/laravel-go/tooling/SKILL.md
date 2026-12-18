---
name: tooling
description: "Use when running or fixing gofmt, go vet, Go tests, build checks, frontend checks or CI for a Laravel Go application."
---

# Laravel Go tooling

Applies to: `go.mod`, `go.sum`, Go source and tests, frontend scripts and CI.

Start from the directory owning `go.mod`. Read the project's `writing-laravel-go-apps`, `AGENTS.md`, scripts and CI. Compare `go version` and `go env GOMOD GOWORK` with the requested toolchain. Check `go list -m -f '{{.Version}} {{.Dir}}' go.laravel.com` and read the appropriate Markdown guide under that module's `docs/`. A local replacement can change which API actually builds.

## Run the project's checks

| Check | Starter command | What to look for |
|---|---|---|
| Go formatting | `gofmt -l` followed by the changed Go paths | Any printed path needs formatting. Apply `gofmt -w` only to the intended files. |
| Static analysis | `go vet ./...` | All packages including tests, with the module's actual build settings |
| Focused tests | `go test ./tests/... -run Post -count=1` | Confirm the intended feature and unit tests ran and the feature test database is isolated. |
| Full suite | `go test ./...` | Include affected jobs, listeners and commands. |
| Compilation | `go build ./...` | Check all packages and the application entry point. |
| Registered routes | `go run . route:list --middleware` | Compare names, verbs, parameters and middleware to the handler callers. |
| TypeScript | `npm run types:check` | Check prop consumers alongside server-side Inertia assertions. |
| Frontend lint and format | `npm run check` | Use the checked-in Vite Plus configuration. |
| Assets | `npm run build` | Use `npm run build:ssr` for an SSR change when available. |

Use the app's actual package manager and scripts. Run frontend checks for affected assets and page contracts. Follow any additional CI checks the project has configured. Use `go test -race` where supported for concurrency-sensitive changes.

## Diagnose the failure

- For an import cycle, trace the package path in the compiler error. Neither `actions` nor `validation` should import the parent resource package. Keep local policy checks in the handler and move genuinely shared logic to its owning package.
- For an unknown framework method, check the installed guide and Go declarations against `go.mod`. For a missing route, migration or worker, inspect the app registries and `bootstrap.Options`.
- For a database failure check driver registration, the effective test connection and permissions to create isolated copies. Keep `laraveltest.RefreshDatabase` enabled for persistence tests.
- Preserve lint, type and build settings. Limit format fixes to the change. Check dependency diffs before keeping them. Use the app's `upgrading-laravel-go` skill only for a requested upgrade.

Report the commands that ran, the scope of any focused checks and any remaining failures. A list of unformatted files counts as a failed format check even when `gofmt -l` exits successfully.
