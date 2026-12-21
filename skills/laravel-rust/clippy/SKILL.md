---
name: clippy
description: "Use when running, configuring, or fixing rustfmt, Clippy, or the frontend lint and type checks in a Laravel Rust app, when CI's formatting or lint step fails, or when asked to add stricter lints."
---

# Clippy and formatting

Applies to: `Cargo.toml` (`[lints]`), `clippy.toml`, `rustfmt.toml`, `.github/workflows/**`, `src/**`, `tests/**` and `resources/js/**`.

This builds on the verification steps in the official `upgrading-laravel-rust` and `inertia-frontend` skills, and on the skeleton's `.github/workflows/ci.yml`. CI runs these checks; run the same ones locally:

| Check | Command | Fix with |
|---|---|---|
| Rust formatting | `cargo fmt --check` | `cargo fmt` |
| Rust lints | `cargo clippy --all-targets -- -D warnings` | The code |
| Rust tests | `cargo test` | See `tests` |
| TypeScript | `npm run types:check` | The code |
| Frontend lint and format | `npm run check` | `npm run check:fix` for formatting, the code for lints |
| Frontend build | `npm run build` | The code |

## Rules

- Follow the project's configuration and never weaken it to get a pass:
  - Don't edit `rustfmt.toml`. The skeleton sets `max_width = 120`, so format with `cargo fmt`, not by hand to another width.
  - Don't lower a level in `[lints]`, delete a lint, or raise a threshold in `clippy.toml`.
  - Don't add `#[allow(..)]`, `#![allow(..)]`, `#[expect(..)]` or `#[rustfmt::skip]`, and don't pass `-A`, `--cap-lints` or a narrower target than `--all-targets`.
  - Don't edit the frontend's lint or format configuration either.

  Fix the code instead. Restructure it when a lint objects to its shape, such as too many arguments or too much nesting, rather than hiding the warning.
- If a lint really is wrong for one case, stop and ask. With the user's approval, use the narrowest `#[expect(clippy::name, reason = "..")]` on that one item, so it fails once the lint stops firing.
- Lints run on `--all-targets`, so tests and examples follow the same rules as `src/`.
- Run `cargo clippy --fix` or `npm run check:fix` only when asked, and read the diff they make.
- For a handler passing many form fields, keep the validated input intact and borrow it in the action. Pass independent services or models separately (see `actions`).

## Adding stricter lints

Only when the user asks for it. The skeleton has no `[lints]` table and no `clippy.toml`.

- Add lints to `Cargo.toml` one at a time, each with a reason the user agreed to, and fix every hit in the same change.
- Lint groups such as `clippy::pedantic` can flag the skeleton's own handlers and factory states. Check the impact first and prefer individual lints.
- A threshold in `clippy.toml`, such as `cognitive-complexity-threshold`, applies to the skeleton's code too. Check what it reports before agreeing on a number.

## Verify

Report each command you ran and its result. When you checked only part of the project, say which part, and that CI still runs the full set.
