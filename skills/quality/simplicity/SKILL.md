---
name: simplicity
description: Use when reviewing a change for complexity it didn't need - nested conditionals, pass-through functions, options and generality nothing uses, checks the types already rule out, and comments that no longer match the code.
---

# Simplicity

Applies to: reviewing the code a change adds or alters. Project guidance (`AGENTS.md`, `CLAUDE.md`, the project's lint configuration) wins over these defaults. The stack skills decide where code lives: in a Laravel Rust app, `laravel-rust/architecture`, `laravel-rust/handlers` and `laravel-rust/actions` own placement and layering, and this skill judges only what's inside each file.

Simple code does what the task needs, in steps a reader can follow once. A simpler version must keep the behaviour the same: same inputs, same outputs, same errors.

## What to look for

- **More than was asked.** An option, input format or configuration that neither the spec nor real data needs. When correctness forces one (a CSV name can contain a comma), the change should say why.
- **Checks the types already rule out.** Validation belongs at the boundary: the request's input struct, files, external APIs. Inside, a check on something the signature already guarantees is noise: `unwrap_or_default()` on a value that can't be missing, an `Option` re-checked after `Valid<T>` required it, a length check `max_length` already made, or `typeof` and `?? []` on a typed TypeScript prop.
- **More than one idea per expression.** Nested `if`/`else` or ternaries where early returns, a `match` or a lookup table would read straight down. A long iterator or query chain doing several things that would read better as named steps. A regex with a callback where plain string methods work.
- **Layers that only forward.** A function that just calls another, an unused parameter, dead code. Layers that project guidance or a stack skill prescribes are not this, even when one only forwards: in the domain-driven layout, a feature's empty validation struct and an action that only returns the bound model stay (see `laravel-rust/architecture`).
- **Structure removed to save lines.** Separate concerns merged, or a helper that names a real step inlined. Fewer lines is not the goal. `laravel-rust/actions` asks for small functions with helpers that name decisions, and that wins over shortening.
- **Names that don't say what things are.** `i`, `data2` or `tmp` where `invoice` or `pending_invites` would. Short names are fine for indexes and tiny closures.
- **Comments that don't explain why.** Comments restating the code, comments the code contradicts, and references to temporary states ("for now", "new version").

## Example

```rust
// Before: the answers are buried in nested branches
pub fn before(i: &Invoice) -> &'static str {
    if i.paid_at.is_none() {
        if i.due_at.is_past() {
            if i.reminded_at.is_some() {
                "Overdue (reminded)"
            } else {
                "Overdue"
            }
        } else {
            "Open"
        }
    } else {
        "Paid"
    }
}

// After: early returns, then one match, each answer readable on its own
pub fn status(invoice: &Invoice) -> &'static str {
    if invoice.paid_at.is_some() {
        return "Paid";
    }

    if !invoice.due_at.is_past() {
        return "Open";
    }

    match invoice.reminded_at {
        Some(_) => "Overdue (reminded)",
        None => "Overdue",
    }
}
```

## Reporting

Complexity the change introduces, with a simpler version that behaves the same, is a finding under `review`'s evidence rules: name the `path:line`, show the simpler version, and confirm it keeps the behaviour. Examples: a nested conditional, a pass-through function, an unused parameter, an option or generality nothing uses yet, a check the types already rule out, a misleading comment. Complexity that predates the change, and matters of taste with no rule behind them, go under Notes.

Lints the project runs (`cargo clippy --all-targets -- -D warnings`, `npm run check`) report their own findings; cite the failing command instead of listing what it would say (see `laravel-rust/clippy`).

## When you wrote the change

Re-read your own diff once, as a stranger would, and apply the same checks before handing it over. Simplify only the code you changed, then re-run the checks you already ran.
