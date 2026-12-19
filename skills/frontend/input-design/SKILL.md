---
name: input-design
description: Use when designing, building or reviewing web form fields and their validation feedback.
---

# Input design

- **Labels** — Always provide a visible label linked to the input. Reserve placeholders for examples, such as “name@example.com” beneath an **Email** label.
- **Required fields** — Omit the HTML `required` attribute and any equivalent component prop unless explicitly requested. Native validation can block submission before the backend can return its field errors.
- **Error feedback** — Let the backend validate missing values. Show each returned message directly below its field. While the error is present, set `aria-invalid="true"` on the field and link it to the message with `aria-describedby`.
