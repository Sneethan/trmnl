"""Isolated development server. No plugin lifespan, database, OAuth or webhook routes."""
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

from .config import settings
from .main import (
    MELBOURNE_TZ, STOP_MODES, _clock, _parse_platforms, _selection, fetch_departure_data,
    jinja_env, render_views, search_stations, stop_services,
)


def sample_views(clock_format: int) -> dict:
    now = datetime.now(timezone.utc)
    departures = []
    for route, destination, offsets in [
        (553, "Preston", (3, 33, 63)),
        (561, "Macleod", (7, 27, 47)),
    ]:
        for offset in offsets:
            at = (now + timedelta(minutes=offset)).isoformat()
            departures.append(dict(
                route_id=route, route_number=str(route), direction_id=0, destination=destination,
                scheduled_departure_utc=at, estimated_departure_utc=at if offset < 30 else None,
            ))
    return render_views(dict(
        route_type=2, stop_id=10792, station_name="Reservoir Station/Edwardes St",
        clock_format=clock_format, updated_at=_clock(now, clock_format), departures=departures,
    ))


async def preview_page():
    html = jinja_env.get_template("preview.html").render(
        preview=True, route_type=2, stop_id="", station_name="", api_prefix="/dev/preview",
        samples={fmt: sample_views(fmt) for fmt in (12, 24)},
    )
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


async def preview_render(
    stop_id: int = Form(gt=0),
    station_name: str = Form(min_length=1, max_length=300),
    route_type: int = Form(),
    platform_numbers: str = Form("", max_length=100),
    service: list[str] = Form([]),
    clock_format: int = Form(12),
):
    selected = _selection(route_type, service, clock_format)
    try:
        platforms = _parse_platforms(platform_numbers) if route_type == 0 else None
    except ValueError:
        raise HTTPException(422, "Enter platform numbers separated by commas.") from None
    data = await fetch_departure_data(stop_id, route_type, platforms, selected, clock_format)
    data["station_name"] = station_name
    formats = (12, 24) if route_type in STOP_MODES else (12,)
    views = {}
    for fmt in formats:
        if route_type in STOP_MODES:
            data["clock_format"] = fmt
            data["updated_at"] = _clock(datetime.now(MELBOURNE_TZ), fmt)
        views[fmt] = render_views(data)
    return JSONResponse(views, headers={"Cache-Control": "no-store"})


def create_app() -> FastAPI:
    preview = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if not settings.dev_preview:
        return preview

    @preview.exception_handler(httpx.HTTPError)
    async def ptv_error(request, exc):
        return JSONResponse({"detail": "PTV is unavailable. Try again shortly."}, status_code=502)

    preview.add_api_route("/dev/preview", preview_page)
    preview.add_api_route("/dev/preview/render", preview_render, methods=["POST"])
    preview.add_api_route("/dev/preview/api/stations/search", search_stations)
    preview.add_api_route("/dev/preview/api/stations/services", stop_services)
    return preview


app = create_app()
