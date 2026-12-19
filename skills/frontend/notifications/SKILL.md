---
name: notifications
description: Use when communicating successful actions, validation errors or request failures in a web UI.
---

# Notifications

- **Success** — Show a single short toast after a user action succeeds, such as “Customer saved.” Reuse the project's toast system so redirects and page updates don't announce the same result twice.
- **Validation** — Show each error inline at its field. Avoid duplicating the field errors in a toast.
- **Other failures** — Explain what failed and how to recover. For example, “Upload failed. Check your connection and try again.” Offer **Retry** when repeating the action is safe.
