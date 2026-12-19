---
name: table-design
description: Use when designing, building or reviewing a data table in a web UI, including its layout, row actions, toolbar or pagination.
---

# Table design

- **Width** — For a table with few columns, such as three, size the container to its content and centre it horizontally. Cap it at the available width.
- **Numbers** — Right-align numeric and monetary values and their column headers so amounts are easy to compare.
- **Toolbar** — When both controls are present, align the search field with the table's left edge and the Add button with its right edge.
- **Actions column** — Keep the column just wide enough for its controls. Use icon buttons with accessible names and tooltips on hover and keyboard focus. Show all actions when there are three or fewer. Otherwise, keep the three most important visible and put the rest in a **More actions** dropdown. Give each menu item an icon and the action name.
- **Pagination** — Always use the pagination component from shadcn/ui or the project's chosen UI library for paginated tables. Never build custom pagination controls.
