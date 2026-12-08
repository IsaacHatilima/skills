---
name: deslop
description: Use when reviewing a branch for AI-generated slop - comments that narrate the change or don't match the file's style, defensive checks and swallowed errors on trusted paths, lint suppressions and casts that silence the compiler, needless nesting, leftover debug output, and anything else that doesn't look like the surrounding code.
---

# Deslop

Applies to: reviewing the diff of a branch against its base. Slop is code that works but reads as if it was generated without looking at the file it landed in. Use `simplicity` for clarity in general and `thermo-nuclear-review` for structure; this skill is about fitting in.

## What counts as slop

Compare each changed hunk with the code around it, in the same file and its neighbours. Slop is:

- **Comments that don't belong:** narration of the change ("Added validation for X", "Updated to use Y"), comments restating the next line, section banners or doc comments the file doesn't use elsewhere, and comment density far above the neighbouring code. A Laravel Rust project may set its own comment style in `AGENTS.md`; follow it.
- **Defensive code on trusted paths:** checks, fallbacks and error handling around values the types or the boundary already guarantee. In Rust: `unwrap_or_default()`, `.ok()`, `let _ =` or a `match` that logs and continues where the file propagates errors with `?`; an `Option` re-checked after validation required it. In TypeScript: `typeof` guards, `?? []` on typed props, and try/catch around code that can't throw.
- **Silenced tools:** `#[allow(..)]`, `#[expect(..)]` or `#[rustfmt::skip]` added to quiet a lint or the formatter, `.unwrap()` or `.expect()` used to dodge an error type, an `as` cast that hides a truncation, and in the frontend `as any`, `as unknown as T`, `@ts-ignore` or `@ts-expect-error`. `laravel-rust/clippy` says when a suppression is allowed at all.
- **Needless nesting:** conditionals nested where early returns or a `match` would read straight down, and `else` after a `return`.
- **Leftovers:** debug output (`dbg!`, `println!`, `eprintln!`, `console.log`), commented-out code, unused imports and variables, and `TODO`s or `todo!()` for work the change itself should have done.
- **Style drift:** naming, error handling, logging, imports or formatting that differ from the file's own conventions, such as a new error type where the module returns an existing one, or a bespoke helper beside the one the file already uses.

## Reporting

Slop the branch introduces is a finding, under the same evidence rules as any other (`review`): name the `path:line`, the neighbouring code it departs from, and the edit that removes it while keeping behaviour the same. Group repeats of one pattern into a single finding with every location. Slop that predates the branch goes under Notes.

## When you wrote the change

Before you hand over, read your diff hunk by hunk against its surroundings and remove the slop. Keep behaviour unchanged unless you're fixing a clear bug. Make small, focused edits, not broad rewrites, and touch only lines the branch already changes.
