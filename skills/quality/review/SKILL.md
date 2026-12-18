---
name: review
description: Use when reviewing a diff, branch, or pull request and deciding what blocks the merge, especially when findings mix real bugs with pre-existing problems, style preferences, or claims about code outside the diff.
---

# Review

Applies to: reviewing any change. The invoking workflow sets the report format; this skill decides what goes in it. Use `simplicity`, `deslop` and `thermo-nuclear-review` for code quality, `security-review` for security, and the stack skills (`laravel-rust/*`) for conventions.

A review is useful when every finding is real, caused by this change, and fixable from what it says.

## What blocks

| Put under Findings                                                                                 | Put under Notes                                |
| -------------------------------------------------------------------------------------------------- | ---------------------------------------------- |
| A bug the change introduces: wrong result, crash, data loss, broken contract                       | Problems that exist on the base branch too     |
| A spec requirement or acceptance criterion the change misses                                       | Taste: naming or layout with no rule behind it |
| A broken rule from project guidance or a selected skill                                            | Optional improvements and follow-ups           |
| Introduced complexity with a simpler equivalent (`simplicity`)                                     | Questions you couldn't settle from the code    |
| A swallowed error: an ignored `Result`, a fallback default that hides a failure, an empty catch    |                                                |
| A missing test for a behaviour the change adds, named by the bug it would catch                    |                                                |

A new path from changed code into an old problem is a finding. Sending user input to an existing unsafe query is one.

Rules from a selected skill count as project guidance. In a Laravel Rust app with the domain-driven block in `AGENTS.md`, the layout it declares is the agreed architecture: judge whether each piece is in its declared place, not whether the place should exist.

Apply the shared 120-character limit in `catalog.md` to changed code. Respect its exceptions for UI rendering, email templates, PDF generation and similar layouts. In a mixed file, check the application logic separately.

## Verify before you report

- Read the code behind every claim. If the claim depends on lines the diff doesn't show, such as imports, callers, or a sibling handler, open the file. If you can't, write it as a question under Notes.
- Name the trigger: the input, state, or caller that makes the problem happen. If you can't name one, it isn't a finding.
- Run the project's checks on the changed scope and report the failing command. In a Laravel Rust app these are `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`, `npm run types:check`, `npm run check` and `npm run build` (see `laravel-rust/clippy`). Don't hand-list what a tool would report.
- One finding per root cause. Each says where (`path:line`), what triggers it, the impact, and the fix.

## Tests

Judge tests by behaviour, not coverage percentage. For each changed behaviour, ask which test fails if it breaks. Check allowed and refused callers, error paths, and boundary values. Flag tests that assert implementation details, or tests that were weakened, skipped, or deleted to pass. `laravel-rust/tests` lists what a Laravel Rust feature's tests must cover, and what the in-process test client can't show.
