# Preview workflows

## Local verification

- Keep the project's renderer and source layout. For private Liquid packages, inspect commands supported by the installed `trmnlp` version. Use `trmnlp serve` for a local preview when needed and use PNG rendering when available to inspect bit depth and dithering. Use local fixture variables in `.trmnlp.yml` or the project's existing fixture mechanism. Review imported transforms before previewing them locally or disable transform execution and provide the merge variables as fixtures.
- In the FastAPI/Jinja transit repo, exercise the existing render path in a fixture-backed process. Check the returned view keys and HTML. Avoid starting a configured producer or scheduler merely to see what a template looks like.
- For export work, check the resulting archive against the target import format and inspect its contents for credentials or live user data. Tools such as `trmnlp push`, import, or deploy workflows write to a hosted instance. Use them when the requested task includes that action.

## Hosted preview and live changes

Discover the connected tools first. A plugin key typically exposes single-instance tools. OAuth account access usually groups actions under read/write tools, or exposes individual actions. Inspect the available schema for parameters and valid view names.

| Operation | Single-plugin MCP | Account MCP |
| --- | --- | --- |
| Read the current data | `MergeVariablesShowTool` | `AccountPluginSettingsReadTool` → `getMergeVariables` |
| Check settings and logs | `IntegrationsShowTool`, `IntegrationsLogsTool` | `getPluginSettingDetails`, `getPluginSettingLogs` |
| Refresh polling data if in scope | `IntegrationsRefreshDataTool` | `AccountMarkupWriteTool` → `startRefresh`, then `AccountMarkupReadTool` → `getRefresh` when a job ID is returned |
| Read markup before editing | `MarkupsReadTool` | `AccountMarkupReadTool` → `readMarkup` |
| Save an authorized edit | `MarkupsWriteTool` | `AccountMarkupWriteTool` → `writeMarkup` |
| Render and inspect | `MarkupsScreenshotTool`, then `AsyncResultTool` if a job is returned | `AccountMarkupWriteTool` → `startPreview`, then `AccountMarkupReadTool` → `getPreview` |

- Confirm the target plugin instance and view. Read current markup and data first. For a webhook instance with no data, send a minimal representative payload only if populating that instance is in scope. Treat lint warnings about unknown variables as a signal to check the contract.
- Treat a hosted write as a saved change. If the user asked for local work or a review, keep the draft local. After a live write, preview the affected views and inspect the actual output. Account previews generally render saved markup and take a single view per job. Read the live tool schema before assuming it can preview an unsaved draft or batch views.
- Follow returned asynchronous job IDs with the matching result operation. Stop if the render allowance is exhausted or the connection lacks access. Report the server's limit or missing permission. A 404 warrants checking the target ID and permitted instance list.

[TRMNLP](https://github.com/usetrmnl/trmnlp) · [TRMNL MCP](https://help.trmnl.com/en/articles/17432548-mcp-server) · [TRMNL private plugins](https://help.trmnl.com/en/articles/9510536-private-plugins)
