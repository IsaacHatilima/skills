# Quality

Applies to: every stack. Every installation includes all quality skills, even when no stack is selected.

They are the reviewers' standard, not the builder's: the builder keeps its own simplify pass and the stack's lint skill. Every spec assigns every skill marked Required to the roles named here, whatever the stack and whether or not those reviewers are routed. The factory refuses a READY spec without them, and one that isn't installed makes the spec BLOCKED, like a missing stack skill.

## Skills

| Skill id | Roles | Required | When |
|---|---|---|---|
| `quality/simplicity` | reviewer-code | yes | Application code changes: the smallest change that fully meets the spec. |
| `quality/deslop` | reviewer-code | yes | Application code changes: slop the diff adds. |
| `quality/thermo-nuclear-review` | reviewer-code | yes | Application code changes: the code reviewer's approval bar. |
| `quality/review` | reviewer-code | yes | A code change is reviewed: what counts as evidence, and how to write a finding. |
| `quality/security-review` | reviewer-security | yes | A code change is reviewed for security, alongside the stack's security skill such as `laravel-rust/security` or `laravel-php/security`. Read only the reference checklists for the surfaces the diff touches. |

## Review notes

Where a quality skill overlaps a stack skill, the stack skill decides placement, layering and how the framework enforces a control, and its rules count as project guidance; the quality skill decides what counts as a finding, how it's proven, and how severe it is.
