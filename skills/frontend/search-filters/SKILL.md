---
name: search-filters
description: Use when adding or changing search, filters or their interaction with pagination and URL state.
---

# Search and filters

- **Search** — Update the input immediately and debounce requests as the user types. Only display results for the latest query.
- **URL state** — Keep active filters and shareable search terms in the URL. Restore the controls and results from it on reload and browser navigation. Keep sensitive input out of the URL.
- **Pagination** — Return to page one when the search or filters change. Preserve the active criteria when moving between pages.
- **Reset** — Offer **Clear filters** when filters are active. Reset their controls and URL parameters together, preserving unrelated settings such as sort order.
