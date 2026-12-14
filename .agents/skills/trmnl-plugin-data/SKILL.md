---
name: trmnl-plugin-data
description: Design or debug how a TRMNL plugin gets its data. Use for polling, webhook producers, transforms, custom fields, merge variables, and backend-rendered TRMNL plugin data contracts.
---

# TRMNL plugin data

1. Identify the existing render path and source of truth. Private recipes usually render Liquid with merge variables. A backend-rendered plugin may use Jinja or another engine and send HTML. In this repo, follow the FastAPI/Jinja path and its existing webhook or public markup contract.
2. Inspect representative data before writing bindings. For an existing private instance, read settings and merge variables with the available TRMNL MCP tools. If the data is empty or stale, inspect logs and refresh polling or send a sample webhook only when that live operation is in scope. Re-read the variables after the update. For local work, derive a fixture from the existing producer, an export, a supplied sample, or a verified upstream schema. Use synthetic values with the same shape and label them as fixtures.
3. Define the contract the display consumes. Record field names, types, units, timestamps and time zone, sorting, and what missing values mean. Include an empty payload and a crowded or long-text case alongside a typical payload. Keep zero distinct from missing. Normalize and bound the data in the producer or a transform so the template can focus on formatting and layout.
4. Use the connected source tool or existing API client to inspect data. For a recurring external feed, reuse the producer or scheduler already in place when possible. Refresh data through that path and keep templates stable across refreshes. Send only the fields needed for the screen and keep secrets out of fixtures, merge variables, rendered markup, and logs.

For strategy choices, transforms, or settings YAML, read [data contracts](references/data-contracts.md). Hand the observed or fixture-backed contract to [trmnl-plugin-views](../trmnl-plugin-views/SKILL.md) when writing markup. Use [trmnl-plugin-verification](../trmnl-plugin-verification/SKILL.md) for tool selection and render checks.
