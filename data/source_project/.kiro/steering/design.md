---
inclusion: fileMatch
fileMatchPattern: "frontend/**/*"
---

# Design System

Written on 2026-10-20.

## Colors
- **Primary color: Indigo `#4F46E5`** - used for primary buttons, links and the active board column.
- Neutral greys from the Tailwind `slate` palette.
- Success `#16A34A`, Danger `#DC2626`.

## Typography
- Font family: **Rubik** (supports Hebrew and Latin), fallback `system-ui`.
- Base size 16px, line height 1.5.

## RTL guideline (2026-10-25)
- For Hebrew, set `dir="rtl"` on the `<html>` element.
- Mirror paddings manually with `pr-*` / `pl-*` classes where needed.

## Components
- Buttons have 8px border radius.
- Cards use a 1px `slate-200` border and no shadow.
