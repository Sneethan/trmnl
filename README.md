# Transport Victoria for TRMNL

A Python/FastAPI backend that fetches Melbourne train, bus and tram departures from the PTV Timetable API and renders it on [TRMNL](https://usetrmnl.com) e-ink displays. The display mimics Victoria's Passenger Information Displays (PIDs).

![TRMNL Display](https://cdn.getminted.cc/HFVlN7ta8AIt9yF.jpg)

## Features

- Real-time train departures from Melbourne metro and V/Line stations
- Stopping pattern display with current stop highlighted
- Express stop indication
- Four layout sizes: full, half horizontal, half vertical, quadrant
- Portrait/landscape orientation support
- Two operating modes: push (single user) or public plugin (multi-user OAuth)
- Per-user configurable service type, station, and platform filter

---

## Bus and tram stop boards (prototype)

Choose Bus or Tram in setup or Manage, then search for a stop. Use the API ID returned by search. The number printed on a pole can differ. Each board covers one stop and one mode. Search results include the suburb and route numbers. Select up to three directions. Each checked destination counts separately. At busy stops, filter by route or destination and remove selections above the list. For example, at Reservoir Station/Edwardes St select 553 towards Preston and 561 towards Macleod.

The settings picker uses the mode pictograms and tram palette from the PTV Master Style Guide 2018 (Colour, sections 1.0.9, 1.0.12, 1.0.13 and 1.0.15). The regional train uses the train pictogram in regional purple. Unknown trams use tram green. Bus orange follows the metropolitan bus route colour in [Transport Victoria’s GTFS Schedule](https://opendata.transport.vic.gov.au/dataset/gtfs-schedule/resource/8af7737c-5c9e-4022-aa98-911aa04370a7). Night Tram badges use the same crescent and route list as the e-ink boards.

Setup and Manage use PTV departures to identify active services. For additional directions, the server checks for a positive stop sequence in that direction. PTV can include the opposite side of a route with sequence zero. The public plugin stores the selected route and direction IDs in SQLite. Existing unfiltered installations continue to show all directions until edited. New bus and tram settings require one to three selections. The existing startup migration adds these settings automatically.

The public plugin groups services by route and direction in order of next departure. Full and half-vertical views show up to four groups, and half-horizontal and quadrant views show two. Each group shows up to three times. Choose a 12-hour (default) or 24-hour Melbourne clock. Bold times use PTV estimates. Regular times use the timetable. Past departures are removed when rendering. The display changes only when TRMNL refreshes.

Push mode sends unfiltered data for a private template. The web settings apply to the public plugin. Bus and tram payloads include integer `stop_id`, `route_type`, `station_name`, `updated_at` and a sorted `departures` list. Each entry has integer `route_id` and `direction_id`, text `route_number` and `destination`, and ISO UTC timestamps `scheduled_departure_utc` and nullable `estimated_departure_utc`. An empty list means no upcoming departures. Rail-only fields and stopping patterns are omitted.

## Isolated development preview

Run this from the staging checkout with the project dependencies installed. Only `PTV_DEV_ID` and `PTV_API_KEY` are needed in its local environment. Keep the preview on loopback for local use.

```bash
DEV_PREVIEW=true python -m uvicorn app.preview:app --host 127.0.0.1 --port 8001
```

Open [the preview](http://127.0.0.1:8001/dev/preview). For remote use, put the entire staging hostname behind Cloudflare Access before publishing it through the tunnel. The flag enables routes, it does not authenticate visitors. Leave the production command unchanged.

This standalone app exposes only the preview and its three supporting endpoints under `/dev/preview`. Without the flag they return 404. It never starts the plugin scheduler, opens SQLite or sends a webhook. The production app does not mount these routes.

The initial Reservoir Station sample uses synthetic times. Search for a stop, select directions or platforms, then load live departures. Change screen size, slot, theme or orientation without refetching. Bus and tram boards also support both clock formats. Refresh explicitly for a new snapshot. The sandboxed frame uses the plugin templates and local approximations of TRMNL wrappers. Browser rendering does not emulate device dithering or TRMNL's automatic table sizing.

## Operating Modes

### Push Mode (Single User)

Set `TRMNL_WEBHOOK_URL` in your environment. On startup the app fetches PTV data and pushes it as `merge_variables` to the TRMNL webhook. APScheduler repeats this on your configured interval.

Best for: self-hosted, personal use.

### Public Plugin Mode (Multi-User)

Set `TRMNL_CLIENT_ID` and `TRMNL_CLIENT_SECRET`. TRMNL calls `/trmnl/markup` on demand. Users install via OAuth, configure their station via `/manage`, and departure data is cached per-user in SQLite.

Best for: sharing a plugin with other TRMNL users.

---

## Requirements

- Python 3.11+
- PTV Developer API credentials ([register here](https://www.ptv.vic.gov.au/footer/data-and-reporting/datasets/ptv-timetable-api/))
- A TRMNL device and account

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/Sneethan/trmnl.git
cd trmnl
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

Copy `.env.example` to `.env` (or set environment variables directly):

```env
# Required — PTV API credentials
PTV_DEV_ID=your_developer_id
PTV_API_KEY=your_api_key_guid

# Push mode (single user) — set this OR the OAuth vars below
TRMNL_WEBHOOK_URL=https://usetrmnl.com/api/custom_plugins/YOUR_PLUGIN_ID

# Public plugin mode (multi-user OAuth) — set these OR the webhook URL above
TRMNL_CLIENT_ID=your_trmnl_client_id
TRMNL_CLIENT_SECRET=your_trmnl_client_secret

# Station defaults
DEFAULT_STOP_ID=19843          # Melbourne Central
DEFAULT_ROUTE_TYPE=0           # 0=Train, 1=Tram, 2=Bus, 3=V/Line
STATION_NAME=Melbourne Central
PLATFORM_NUMBERS=              # Optional: comma-separated e.g. 1,2

# Refresh interval (push mode)
REFRESH_MINUTES=5

# Public plugin cache guardrails
PUBLIC_CACHE_SECONDS=60
NO_DEPARTURES_CACHE_SECONDS=30
DEPARTURE_CACHE_GRACE_SECONDS=60
RENDER_FRESHNESS_SECONDS=60

# SQLite database location
DATABASE_PATH=./data/trmnl.db
```

### 4. Run

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`.

---

## Docker

```bash
# Build and run
docker-compose up --build

# Run in background
docker-compose up -d
```

The SQLite database is persisted in a named Docker volume (`trmnl-data`).

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/refresh` | Manually trigger push-mode refresh |
| `GET` | `/install` | OAuth code exchange (redirect from TRMNL) |
| `GET` | `/setup` | Station setup page (shown during install) |
| `POST` | `/setup/save` | Save setup settings and redirect to TRMNL |
| `POST` | `/install/success` | TRMNL webhook: user installed |
| `POST` | `/uninstall` | TRMNL webhook: user uninstalled |
| `POST` | `/trmnl/markup` | TRMNL requests rendered HTML for all layout sizes |
| `GET` | `/manage` | Per-user settings page |
| `POST` | `/manage/save` | Save user settings |
| `GET` | `/api/stations/services` | Bus or tram directions for a stop (`?stop_id=2887&route_type=1&route_id=724&route_id=1041`) |
| `GET` | `/api/stations/search` | Stop and station autocomplete (`?q=flinders&route_type=0`) |

---

## Display Layouts

Four layout variants are rendered for each request:

| Template | Resolution | TRMNL key |
|----------|-----------|-----------|
| `full.html` | 800×480 | `markup` |
| `half_horizontal.html` | 800×240 | `markup_half_horizontal` |
| `half_vertical.html` | 400×480 | `markup_half_vertical` |
| `quadrant.html` | 400×240 | `markup_quadrant` |

Bus and tram views share `stop_board.html`, with the stop name in the header and Transport Victoria and the update time in the shared title bar. Each rail template inherits one layout and a sibling title bar from `_view.html`. The PID components live in `_pid.html`. Shared board styles in `_board.css` use a view-specific selector to keep them inside their mashup slot.

The full view switches between a landscape platform board and a portrait escalator board using `.screen--portrait`. The portrait layout follows [TransportVic’s pre-platform portrait display](https://github.com/TransportVic/vic-pid/blob/master/static/css/metro-lcd/pre-plat-portrait.css). It shows the scheduled time and destination beside the platform and estimated time, followed by one column of up to 15 stops or two balanced columns for longer patterns. Up to four following departures appear at the bottom.

### Rail display data and tests

- `station_name` is the configured station string. `updated_at`, `scheduled_time` and `estimated_time` are Melbourne local time strings such as `9:12 am`. A missing estimate uses the scheduled time. The corresponding `scheduled_departure_utc` and `estimated_departure_utc` fields are ISO 8601 UTC timestamps for cache expiry.
- For rail, `departures` contains up to six services in PTV response order. The first drives the header. An empty list shows the no-departures message. Each row has a destination string, a `train_type` label, a boolean `is_express` and matching `platform` and `platform_label` values. A missing platform is an empty string. Zero is preserved.
- `stop_columns` holds up to four columns of six stops in travel order, each with a string `name` and boolean `is_current` and `is_express` flags. Missing patterns produce an empty list. Half vertical reflows all supplied stops into one track for up to six stops or two balanced tracks for longer routes. Quadrant omits stops. Tables show as many complete departures as fit without a trailing count.

Run `python -m unittest discover -s tests` with the project dependencies installed. The tests use synthetic data and require no live API calls.

---

## Common Station IDs

| Station | Stop ID |
|---------|---------|
| Flinders Street | 1071 |
| Melbourne Central | 19843 |
| Southern Cross | 22180 |
| Flagstaff | 19842 |
| Parliament | 19841 |
| Richmond | 1162 |

Use `/api/stations/search?q=<name>&route_type=<0|1|2|3>` to find the PTV API stop ID.

## Route Types

| Service | Route type |
|---------|------------|
| Train | 0 |
| Tram | 1 |
| Bus | 2 |
| V/Line | 3 |

---

## Public Plugin Setup (OAuth)

1. Register your plugin in the [TRMNL developer portal](https://usetrmnl.com/developers) and obtain `TRMNL_CLIENT_ID` and `TRMNL_CLIENT_SECRET`.
2. Set the following URLs in your plugin config:
   - **Install URL**: `https://your-domain/install`
   - **Markup URL**: `https://your-domain/trmnl/markup`
   - **Manage URL**: `https://your-domain/manage`
   - **Uninstall URL**: `https://your-domain/uninstall`
3. Deploy the app publicly (e.g. Railway, Fly.io, VPS).
4. Users install the plugin from TRMNL; they are walked through a setup page to choose their station before completing install.

---

## Architecture

```
PTV API → PTVClient.get_departures(route_type) + get_stopping_pattern(route_type)
  → fetch_departure_data() builds the snapshot, then the caller adds station_name
  → Public plugin mode → SQLite cache → Jinja2 → four HTML fragments
  → Push mode → TRMNL webhook merge_variables
```

### PTV API Authentication

Every PTV API request is HMAC-SHA1 signed:
- Path includes `?devid=` parameter
- Signature = `HMAC-SHA1(path_with_devid, api_key).hexdigest().upper()`
- Appended as `&signature=` to the URL

### Per-User Caching

In public plugin mode, TRMNL controls plugin refresh and device wake cadence. `_get_fresh_data()` therefore uses only a short API coalescing cache before calling PTV again. Cached data expires at the earliest of `PUBLIC_CACHE_SECONDS`, the first visible departure's estimated UTC time plus `DEPARTURE_CACHE_GRACE_SECONDS`, or `NO_DEPARTURES_CACHE_SECONDS` when no departures are returned. The rendered markup also includes a hidden `refresh_slot` so TRMNL's lazy rendering can detect an intentionally refreshed payload even when the same trains remain visible. Configure the actual plugin refresh rate in TRMNL.

---

## TRMNL Device Compatibility

| Selector | Device |
|----------|--------|
| `.screen--lg` | TRMNL V2/X (1024px+) |
| `.screen--md` | TRMNL OG/OG V2 (800px+) |
| `.screen--sm` | Kindle 2024 (600px+) |
| `.screen--4bit` | 16-shade grayscale (V2/X) |
| `.screen--2bit` | 4-shade grayscale (OG V2) |
| `.screen--1bit` | Monochrome (OG) |
| `.screen--portrait` | Portrait orientation |

Font sizes scale up ~25–30% on `.screen--lg`. Rows 4+ (hidden by default) are revealed on larger screens to show more departures.

---

## License

This project is licensed under the [WTFPL, version 2](LICENSE).
