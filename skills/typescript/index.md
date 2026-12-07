# TypeScript

Applies to: TypeScript in any project, alongside its stack's index. The skill pairs with a stack; it doesn't replace one, and a stack skill wins where it is more specific, such as `nest/dtos` for request schemas.

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `typescript/best-practices` | builder, reviewer-code |  | Any `.ts` or `.tsx` file changes: discriminated unions, branded ids, parsing external data at the boundary, `as` casts and `any`, exhaustive switches. |

## Review notes

A new `any`, an unvalidated `as`, a non-null `!` hiding a missing invariant, a type guard that doesn't check what it claims, or a non-exhaustive switch over a union is a finding when the change introduces it. Scaffolding and factory setup come from the stack's index.
