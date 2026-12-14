import asyncio
import hashlib
import re
import hmac
from datetime import datetime, timezone
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import httpx

MELBOURNE_TZ = ZoneInfo("Australia/Melbourne")


def _clean_stop_name(name: str) -> str:
    return re.sub(r"\s*\b(?:Railway\s+Station|Station|Railway)\b\s*$", "", name, flags=re.IGNORECASE).strip()


def _matches_search_term(stop_name: str, term: str) -> bool:
    normalized_name = _clean_stop_name(stop_name).lower()
    tokens = [t for t in re.split(r"\s+", term.lower().strip()) if t]
    return all(token in normalized_name for token in tokens)


def _is_railway_stop(stop_name: str) -> bool:
    return bool(re.search(r"\b(?:Railway|Railway\s+Station)\b\s*$", stop_name, flags=re.IGNORECASE))


STOP_MODES = {1: "Tram", 2: "Bus"}


class PTVClient:
    BASE_URL = "https://timetableapi.ptv.vic.gov.au"

    def __init__(self, dev_id: str, api_key: str):
        self.dev_id = dev_id
        self.api_key = api_key

    def _sign_url(self, path: str) -> str:
        """Generate signed URL for PTV API."""
        separator = "&" if "?" in path else "?"
        path_with_devid = f"{path}{separator}devid={self.dev_id}"

        signature = hmac.new(
            self.api_key.encode("utf-8"),
            path_with_devid.encode("utf-8"),
            hashlib.sha1,
        ).hexdigest().upper()

        return f"{self.BASE_URL}{path_with_devid}&signature={signature}"

    async def get_departures(
        self,
        stop_id: int,
        route_type: int = 0,
        max_results: int = 6,
        platform_numbers: list[int] | None = None,
        selected: set[tuple[int, int]] | None = None,
    ) -> list[dict]:
        """Get upcoming departures from a stop."""
        path = f"/v3/departures/route_type/{route_type}/stop/{stop_id}"
        params: dict = {}
        if platform_numbers:
            params["platform_numbers"] = platform_numbers
        params["max_results"] = max_results
        params["expand"] = ["run", "direction"]
        if route_type in STOP_MODES:
            params["expand"].append("route")
        async with httpx.AsyncClient() as client:
            async def fetch(pair=None):
                endpoint = path
                query = params.copy()
                if pair:
                    endpoint += f"/route/{pair[0]}"
                    query["direction_id"] = pair[1]
                url = self._sign_url(f"{endpoint}?{urlencode(query, doseq=True)}")
                response = await client.get(url)
                response.raise_for_status()
                return self._process_departures(response.json(), route_type)

            departures = await fetch()
            if route_type not in STOP_MODES:
                return departures[:max_results]

            if selected:
                # Only query individual routes when the stop-wide response
                # doesn't cover a requested direction. Bound extra requests.
                by_pair = {pair: [] for pair in sorted(selected)}
                for dep in departures:
                    pair = (dep["route_id"], dep["direction_id"])
                    if pair in by_pair:
                        by_pair[pair].append(dep)
                sparse = sorted(by_pair, key=lambda pair: len(by_pair[pair]))
                for pair in sparse[:3]:
                    if len(by_pair[pair]) >= 3:
                        break
                    try:
                        extra = await fetch(pair)
                    except httpx.HTTPError:
                        continue
                    matches = [d for d in extra if (d["route_id"], d["direction_id"]) == pair]
                    if len(matches) > len(by_pair[pair]):
                        by_pair[pair] = matches
                departures = [d for group in by_pair.values() for d in group]

        return sorted(departures, key=lambda d: d["estimated_departure_utc"] or d["scheduled_departure_utc"])

    async def stop_services(self, stop_id: int, route_type: int, route_ids: list[int]) -> list[dict]:
        """Use observed services first. Check inactive directions against the route stop list."""
        deps = await self.get_departures(stop_id, route_type, max_results=3)
        options = {
            (d["route_id"], d["direction_id"]): {
                k: d[k] for k in ("route_id", "direction_id", "route_number", "destination")
            } for d in deps
        }
        routes = {d["route_id"]: d["route_number"] for d in deps}
        async with httpx.AsyncClient() as client:
            async def read(path):
                response = await client.get(self._sign_url("/v3/" + path))
                response.raise_for_status()
                return response.json()

            async def check_route(rid):
                directions = await read(f"directions/route/{rid}")
                for direction in directions.get("directions", []):
                    did = direction["direction_id"]
                    if (rid, did) in options:
                        continue
                    stops = await read(f"stops/route/{rid}/route_type/{route_type}?direction_id={did}")
                    # PTV can include both sides of the route in each list.
                    # On route 556 the opposite side has stop_sequence 0.
                    if not any(s["stop_id"] == stop_id and (s.get("stop_sequence") or 0) > 0
                               for s in stops.get("stops", [])):
                        continue
                    if rid not in routes:
                        routes[rid] = (await read(f"routes/{rid}"))["route"]["route_number"]
                    options[rid, did] = dict(route_id=rid, direction_id=did,
                                             route_number=str(routes[rid]), destination=direction["direction_name"])

            ids = sorted(routes.keys() | set(route_ids))
            for start in range(0, len(ids), 4):
                await asyncio.gather(*(check_route(rid) for rid in ids[start:start + 4]))
        return sorted(options.values(), key=lambda d: (d["route_number"], d["destination"]))

    def _process_departures(self, data: dict, route_type: int = 0) -> list[dict]:
        """Transform PTV response into display-ready format."""
        departures = []

        for dep in data.get("departures", []):
            runs = data.get("runs", {})
            run = runs.get(str(dep.get("run_ref"))) or runs.get(str(dep.get("run_id")), {})
            direction = data.get("directions", {}).get(str(dep["direction_id"]), {})

            scheduled = datetime.fromisoformat(
                dep["scheduled_departure_utc"].replace("Z", "+00:00")
            )
            estimated = dep.get("estimated_departure_utc")
            if estimated:
                departure_time = datetime.fromisoformat(
                    estimated.replace("Z", "+00:00")
                )
            else:
                departure_time = scheduled

            destination = run.get("destination_name") or direction.get("direction_name") or "Unknown"
            if route_type in STOP_MODES:
                route = data.get("routes", {}).get(str(dep["route_id"]), {})
                departures.append({
                    "route_id": dep["route_id"],
                    "direction_id": dep["direction_id"],
                    "route_number": str(route.get("route_number") or "\u2013"),
                    "destination": direction.get("direction_name") or destination,
                    "scheduled_departure_utc": scheduled.astimezone(timezone.utc).isoformat(),
                    "estimated_departure_utc": departure_time.astimezone(timezone.utc).isoformat() if estimated else None,
                })
                continue

            platform = dep.get("platform_number")
            is_express = (run.get("express_stop_count") or 0) > 0

            departures.append({
                "destination": _clean_stop_name(destination),
                "scheduled_time": scheduled.astimezone(MELBOURNE_TZ).strftime("%I:%M %p").lstrip("0").lower(),
                "estimated_time": departure_time.astimezone(MELBOURNE_TZ).strftime("%I:%M %p").lstrip("0").lower(),
                "scheduled_departure_utc": scheduled.astimezone(timezone.utc).isoformat(),
                "estimated_departure_utc": departure_time.astimezone(timezone.utc).isoformat(),
                "platform": "" if platform is None else platform,
                "is_express": is_express,
                "train_type": "Ltd Express" if is_express else "Stops All",
                "run_ref": dep.get("run_ref", ""),
            })

        return departures

    async def get_route_stops(
        self,
        route_id: int,
        direction_id: int,
        current_stop_id: int,
        route_type: int = 0,
    ) -> list[dict]:
        """Get stops on a route from the current station onward."""
        path = f"/v3/stops/route/{route_id}/route_type/{route_type}"
        params = {"direction_id": direction_id}
        full_path = f"{path}?{urlencode(params)}"

        url = self._sign_url(full_path)

        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        stops = sorted(data.get("stops", []), key=lambda s: s["stop_sequence"])

        current_seq = next(
            (s["stop_sequence"] for s in stops if s["stop_id"] == current_stop_id),
            0,
        )

        return [
            {
                "name": _clean_stop_name(s["stop_name"]),
                "stop_id": s["stop_id"],
                "is_current": s["stop_id"] == current_stop_id,
                "is_express": False,
            }
            for s in stops
            if s["stop_sequence"] >= current_seq
        ]

    async def search_stops(self, term: str, route_type: int = 0) -> list[dict]:
        """Search for stops by name, filtered to a route type."""
        path = f"/v3/search/{quote(term, safe='')}"
        params = {"route_types": route_type}
        full_path = f"{path}?{urlencode(params, doseq=True)}"

        url = self._sign_url(full_path)

        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        if route_type in STOP_MODES:
            matches = [
                {
                    "stop_id": s["stop_id"], "stop_name": s["stop_name"].strip(),
                    "suburb": s.get("stop_suburb") or "",
                    "routes": [{"id": r["route_id"], "number": r["route_number"]}
                               for r in s.get("routes") or []],
                }
                for s in data.get("stops", [])
                if s.get("route_type", route_type) == route_type
                and all(word in (s["stop_name"] + " " + (s.get("stop_suburb") or "")).lower()
                        for word in term.lower().split())
            ]
            # PTV may match words across the suburb and street names.
            return sorted(matches, key=lambda stop: term.strip().lower() not in stop["stop_name"].lower())

        stops = [
            s for s in data.get("stops", [])
            if _matches_search_term(s.get("stop_name", ""), term)
        ]
        if route_type == 3:
            stops = [s for s in stops if _is_railway_stop(s.get("stop_name", ""))]

        return [
            {"stop_id": s["stop_id"], "stop_name": _clean_stop_name(s["stop_name"])}
            for s in stops
        ]

    async def get_stopping_pattern(self, run_ref: str, current_stop_id: int, route_type: int = 0) -> list[dict]:
        """Get stopping pattern for a specific run.

        Makes two requests to the pattern endpoint:
        1. Without include_skipped_stops — gives us the stops the train calls at.
        2. With include_skipped_stops — gives us ALL stops on the train's actual
           path (including express-skipped ones).

        By diffing the two we know exactly which stops are express, without
        needing the route-stops endpoint (which returns city-loop stops that
        may not be on this run's path at all).
        """
        base_path = f"/v3/pattern/run/{run_ref}/route_type/{route_type}"

        # Request 1: calling stops only
        params = {"expand": ["stop"]}
        url = self._sign_url(f"{base_path}?{urlencode(params, doseq=True)}")
        async with httpx.AsyncClient() as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data_calling = resp.json()

        # Request 2: all stops on the run's path (including skipped)
        params_full = {"expand": ["stop"], "include_skipped_stops": "true"}
        url_full = self._sign_url(f"{base_path}?{urlencode(params_full, doseq=True)}")
        async with httpx.AsyncClient() as client:
            resp_full = await client.get(url_full)
            resp_full.raise_for_status()
            data_full = resp_full.json()

        stops_lookup = {**data_calling.get("stops", {}), **data_full.get("stops", {})}

        def stop_name(stop_id):
            info = stops_lookup.get(str(stop_id), {})
            return _clean_stop_name(info.get("stop_name", "Unknown"))

        # Build set of stop_ids the train actually calls at (from current stop onward)
        calling_ids: set[int] = set()
        found_current = False
        for dep in data_calling.get("departures", []):
            sid = dep.get("stop_id")
            if sid == current_stop_id:
                found_current = True
            if found_current:
                calling_ids.add(sid)

        # Build ordered list of ALL stops on the run's path (from current stop onward)
        found_current = False
        result = []
        for dep in data_full.get("departures", []):
            sid = dep.get("stop_id")
            if sid == current_stop_id:
                found_current = True
            if not found_current:
                continue
            result.append({
                "name": stop_name(sid),
                "stop_id": sid,
                "is_current": sid == current_stop_id,
                "is_express": sid not in calling_ids,
            })

        return result
