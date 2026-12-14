---
name: trmnl-plugin-verification
description: Preview, troubleshoot, and verify TRMNL plugin renders with local fixtures, trmnlp, or TRMNL MCP screenshots. Use when checking Liquid or rendered HTML on ePaper devices or when applying and verifying an authorized live markup change.
---

# Verify TRMNL plugin renders

1. Start from the actual runtime, the changed view sizes, and known data. Pick a typical fixture, a sparse or empty one, and a crowded case where the change makes them relevant. For a binding error or blank screen, use [trmnl-plugin-data](../trmnl-plugin-data/SKILL.md) to inspect the actual merge variables or backend context before adjusting layout.
2. Run the project's existing checks first. For recipes, use the installed `trmnlp` or the project's Liquid tool with fixture-backed checks. For backend plugins, render the application's actual template entry point with test data. Use local PNG or the hosted TRMNL renderer when a device-accurate result matters. A browser HTML preview helps locate CSS and runtime problems. It may skip the final ePaper conversion.
3. Check every changed view plus any view reached by changed shared markup. Prioritize the smallest supported slot or most restrictive bit depth and the actual target device. Add portrait, dark mode, or a different palette when the change affects those conditions. Use actual device keys from the connector or project when requesting a render.
4. Inspect the image. Check that the primary value or next action is readable at a glance, title bars and important rows fit, long text truncates intentionally, missing data has a clear state, and charts or maps have finished rendering. Use diagnostics or logs to distinguish missing data, a Liquid error, a version mismatch, and overflow. Iterate on the specific failure.
5. Report which views, models, and fixtures were checked and which verification level you reached. If you could only validate markup or render HTML, say so.

For hosted tool mappings and local workflow choices, read [preview workflows](references/preview-workflows.md).
