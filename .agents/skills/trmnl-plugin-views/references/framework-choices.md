# Framework choices

## Layout, assets and compatibility

- Breakpoints follow screen width, while view variants are mashup slots. An OG quadrant can still be on an `md:` screen. The nominal OG sizes are 800×480 full, 800×240 half horizontal, 400×480 half vertical, and 400×240 quadrant. Check the actual target and leave room for screen padding and the title bar.
- Use `size:orientation:bit-depth:utility` when combining supported variants, with `dark:` first when applicable. Bit-depth prefixes match exact depth. Check component support before adding a responsive prefix. Use runtime overflow columns only when distribution helps the list. For single-line truncation, use clamp.
- Use framework color tokens and semantic labels. On 1-bit, patterned text and a fill can compete for the same element's background. Put patterned text on a child of the filled element.
- Use `image-dither` for photos and complex imagery that need tonal detail. Use crisp icons in place of emoji. On v3.2+, use `image--adaptive` for single-color transparent SVG or PNG icons so they follow the active theme. Retain the color artwork in multi-color logos. Prefer a self-contained title-bar asset when possible, and verify it through the target renderer.
- For reusable Liquid components, retrieve the specific block from the TRMNL component library and include its `{% template %}` in shared markup before rendering it. Include the base `trmnl_chart` template when using a chart preset.

## Charts and maps

- On v3.2+, use `TRMNLCharts.watch()` and return the chart from its callback. Start with `TRMNLCharts.options({ el })`, merge overrides using axis objects, apply `TRMNLCharts.series()` for the palette, and scale dimensions via `TRMNLPaint.px()`. Load Highcharts' pattern-fill module for low bit depths. Allow the framework and chart dependencies to finish loading. Serialize Liquid data with `json` for its JavaScript context and avoid hand-building quoted strings from source data.
- For a new chart on v3.2+, use the base guide for data shape and chart types and the v3 supplement for the palette and typography. Existing charts on older pins need the implementation supported by that pin. Check the pin and runtime globals first when an adaptive chart appears blank.
- On v3.3+, build static MapLibre maps inside `TRMNLMaps.watch()` using `TRMNLMaps.options()`. Keep attribution visible, use the framework readiness hook, and select a simple preset for small views. Use instance settings for tile credentials and check the provider's terms before fleet use.

## v2 to v3 visual parity

Apply the original-token mapping once across changed views and shared markup. Use a single lookup replacement so `gray-40` and `gray-45` can swap without cascading. For older `gray-1` through `gray-7` tokens, map directly to `gray-10` through `gray-70` in steps of ten as directed by the supplied supplement. Compare the converted 1-bit preview with the original, and keep the scope to visual parity unless the user asks for a redesign.

| Source suffix | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 | 65 | 70 | 75 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Target suffix | 10 | 10 | 15 | 15 | 25 | 25 | 45 | 40 | 60 | 60 | 70 | 70 | 75 | 75 |

[Framework documentation](https://trmnl.com/framework) · [Upstream template guide](https://github.com/usetrmnl/trmnl-agent-skills/blob/main/dist/codex/refs/template_guide.md) · [Upstream v3 supplement](https://github.com/usetrmnl/trmnl-agent-skills/blob/main/dist/codex/refs/framework_v3_guide.md) · [Component library](https://components.trmnl.com/llms.txt)
