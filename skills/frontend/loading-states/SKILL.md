---
name: loading-states
description: Use when displaying a page, list or component during initial loading or background refresh.
---

# Loading states

- **Initial load** — Use skeletons that match the expected content. For a table, keep the headers and align placeholder cells with the columns. Wait for the response before showing an empty state.
- **Background refresh** — Keep existing data visible while fetching updates. Show a subtle progress indicator near the affected content. If the refresh fails, keep the previous data and offer a retry.
