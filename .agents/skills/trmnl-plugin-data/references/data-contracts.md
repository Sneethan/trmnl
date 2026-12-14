# Data contracts

## Pick the strategy

| Existing source | TRMNL path |
| --- | --- |
| Reachable endpoint that responds promptly | Polling. Inspect the actual response. Multiple polling URLs expose indexed roots such as `IDX_0` and `IDX_1`. |
| External worker, automation, or source that requires server-side access | Webhook. The producer sends a compact `merge_variables` object. Check the stored merge behavior when removing keys or replacing lists. |
| Infrequently edited data or a standalone demo | Static. Use synthetic data for demonstrations and recipe previews. |
| Data already available in another TRMNL instance | Plugin Merge. Inspect the selected instances and the resulting merge variables. |
| Slow asynchronous producer | Async Polling. Use the callback supplied for that run and send the payload when ready. This strategy skips transforms. |
| Data-free display | None. Use the platform's `trmnl` variables if needed. |

For backend-rendered plugins, preserve the existing response keys and data flow. In this transit repo, inspect `app/main.py`, `app/trmnl_client.py`, and `app/templates/` to see how the public markup response and webhook data are assembled. A private Liquid recipe uses a different packaging and rendering path.

## Transform and validate

- Confirm the configured runtime before editing its entry point. The default JavaScript runtime calls `transform(input)` or reads `result` and has no network access. Serverless scripts use `run(input)` (`run($input)` in PHP) and can access the network. Return an object whose top-level keys match the view contract.
- Read fixtures for each response root. Test the runtime entry point with representative, sparse and malformed input. When a fetch fails, preserve a usable known-good payload or return an explicit unavailable state consistent with the view contract.
- If you need state across refreshes, read `input.trmnl.state` and return an object under `trmnl_state` (8 KB limit). Polling inputs and the transform see the previous state. Liquid sees the saved state at `trmnl.state`. New instances start empty. Bound history and test a first run and a repeat run.
- For Liquid, use observed keys at the top level and read settings through `trmnl.plugin_settings.custom_fields_values`. Use `trmnl.user.time_zone_iana` for viewer context and the fetch timestamp when displaying freshness. A refresh timestamp and the time reported by the source can differ.

## Custom fields and packaging

- Each custom field needs `keyname`, `field_type` and `name`. Fields are required unless marked `optional: true`. Select values are lowercased, so use a default matching the stored value. Quote string defaults such as `"no"`.
- Use a server-side `remote:` block for authenticated `xhrSelect` requests. Browser-side `endpoint:` is for public endpoints. Keep connection secrets server-side.
- For a private recipe export, keep `settings.yml`, the supported view files, `shared.liquid` when used, and the configured transform at the root of the ZIP. In a `trmnlp` project these source files live under `src/`. Use an existing export or the import spec for the settings fields and accepted values.

[Private plugin strategies](https://help.trmnl.com/en/articles/17434705-plugin-strategies) · [Serverless transforms](https://help.trmnl.com/en/articles/14130649-serverless) · [Saved state](https://help.trmnl.com/en/articles/16777795-saved-state) · [Import and export](https://help.trmnl.com/en/articles/10542599-importing-and-exporting-private-plugins)
