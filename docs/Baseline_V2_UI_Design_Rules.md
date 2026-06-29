# Baseline V2 UI Design Rules

## Filter Toolbar UI Rules

Baseline V2 UI optimization must start with DOM, CSS, and JS hierarchy inspection. Confirm the actual structure and class names before changing layout styles, so updates target the correct layer and do not affect unrelated page sections.

Current Baseline V2 filter toolbar DOM:

- Container: `.bv2-filterbar.baseline-filter-bar`
- Order: Sheet / Date / Y-axis mode / Search input / Reset
- Key classes:
  - `.bv2-field--compact`
  - `.bv2-field--sheet`
  - `.bv2-field--select`
  - `.bv2-field--search.baseline-search-field`
  - `.baseline-filter-bar > .bv2-button`

Desktop grid rule:

```css
grid-template-columns: repeat(3, 240px) 340px 96px;
```

Responsive rules:

- Below `1180px`: `repeat(2, minmax(220px, 1fr))`
- Below `720px`: single column

The search input should fill the remaining available width.

The reset button should remain fixed at `96px`.

Do not add a visible `Search` label before the search input. Keep the search input placeholder only.

## Data Detail Summary Rules

Lightweight summary sidebars should be merged into the main data card header when they compress the primary table and contain only simple metrics/status information.

Use this pattern only when the side panel contains simple metrics or status values that can be represented as compact inline chips. Do not merge side panels that contain forms, workflow actions, charts, complex analysis, abnormal reason analysis, recommendation text, or persistent inspector behavior.

The data detail layout should use a single full-width main card when the summary is lightweight. The card header should keep the data title on the left and place compact summary chips on the right. Pagination remains at the bottom of the data card, and table horizontal scrolling should be preserved when columns overflow.

Compact summary chips should use:

- Height around `28px` to `32px`
- Font size around `12px` to `13px`
- Light gray background
- Rounded corners
- Muted label text
- Stronger value text
- Status as a small badge

## Shared Internal Page Rules

Baseline V2 internal pages should reuse the same visual system and page framework while keeping module-specific business content in configuration. Shared structure may include the page header, action buttons, filter toolbar styling, chart card grid, full-width data detail card, summary chips, table styling, horizontal scrolling, and pagination.

Do not copy Offline & Inline-specific fields into other modules. Module-specific filters, chart metrics, table columns, summary chips, data rows, page title, description, and terminology should be supplied by page configuration.
