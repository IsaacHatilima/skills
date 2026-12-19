---
name: button-design
description: Use when designing or reviewing form and dialog buttons or buttons that trigger actions such as uploads and deletions.
---

# Button design

- **Priority** — Give each form or dialog one primary action. Style **Cancel** as a secondary button and use `type="button"` inside a form so it can't submit.
- **While submitting** — Always disable the button and show progress inside it. Use a spinner or change the label to match the action, such as “Deleting…” or “Uploading…”. For icon-only buttons, swap the icon for a spinner and keep the accessible name.
- **When finished** — Use the same pending state for both the disabled state and the loading indicator. Restore the button’s usual content and enabled state when the request succeeds, fails or is cancelled.
