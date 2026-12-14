---
name: trmnl-plugin-views
description: Design and implement glanceable TRMNL plugin views in Liquid or backend-rendered HTML. Use for ePaper layout across full, half-horizontal, half-vertical and quadrant views, and for adaptive charts, maps, icons, and framework migrations in a plugin.
---

# TRMNL plugin views

1. Check the template engine, framework version or pin, supported view sizes, and target devices. Before binding fields, read observed merge variables or the backend's existing context and fixtures. Use [trmnl-plugin-data](../trmnl-plugin-data/SKILL.md) if the shape is unknown.
2. Give each supported size its own content budget. In full view, show the main result and supporting context. In half horizontal, arrange essentials across the page. In half vertical, stack the essentials and clamp long labels. In quadrant, choose one metric, chart, or short list. Use the viewer's primary question to decide what fits.
3. Use a single `.layout` per plugin view with an optional sibling `.title_bar`. TRMNL supplies the outer wrappers. Use grid spans for proportional splits, flex for content-sized groups, and columns for item lists that need distribution. Give each `.item` a `.meta` element, even when empty.
4. Use framework utilities and data attributes for new markup. Match existing design and shared code when editing a plugin. Preserve deliberate styling in a targeted change. In a Liquid recipe, define reused partials in `shared.liquid` and pass what each partial needs. In a backend plugin, use the existing engine and include conventions.
5. Check glanceability through typography, contrast, and spacing. Use text or icons for status, with color as reinforcement. Use `data-clamp` for long copy, `data-fit-value="true"` for variable-length metrics, and `data-table-limit="true"` when tables need to fit a height budget. Use explicit empty states and keep important content legible in grayscale.

Use the existing `trmnl-framework` skill for exact primitives and utility syntax when available. For version-specific behavior or image handling, read [framework choices](references/framework-choices.md). Use [trmnl-plugin-verification](../trmnl-plugin-verification/SKILL.md) to select previews and check the render.
