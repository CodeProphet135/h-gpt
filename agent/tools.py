"""The agent's tools.

Each tool is three things bundled together:
  1. A Pydantic model describing its arguments -> this is also the JSON Schema we
     hand to the model for function calling (`model_json_schema()`).
  2. An async function that actually does the work.
  3. A short description the model reads to decide when to call it.

We register them in TOOLS, and expose:
  - TOOL_SCHEMAS: the list passed as `tools=` to the Responses API.
  - dispatch():   validate raw JSON args with Pydantic, then run the tool.

Both tools here use free, key-less public APIs so the demo runs out of the box.
"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

import httpx
from pydantic import BaseModel, Field

from .observability import logfire

# --------------------------------------------------------------------------- #
# Tool 1: get_weather (Open-Meteo — no API key needed)
# --------------------------------------------------------------------------- #


class WeatherArgs(BaseModel):
    city: str = Field(description="City name, e.g. 'London', 'Tokyo', 'San Francisco'.")


# A tiny subset of WMO weather codes -> human text.
_WMO = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "depositing rime fog", 51: "light drizzle", 53: "drizzle",
    55: "dense drizzle", 61: "slight rain", 63: "rain", 65: "heavy rain",
    71: "slight snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
    81: "rain showers", 82: "violent rain showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}


async def get_weather(args: WeatherArgs) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        # 1) Geocode the city name -> lat/lon.
        geo = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": args.city, "count": 1},
        )
        geo.raise_for_status()
        results = geo.json().get("results")
        if not results:
            return {"error": f"Could not find a place called '{args.city}'."}
        place = results[0]

        # 2) Fetch the current weather for those coordinates.
        wx = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            },
        )
        wx.raise_for_status()
        current = wx.json()["current"]

    return {
        "location": f"{place['name']}, {place.get('country', '')}".strip(", "),
        "temperature_c": current["temperature_2m"],
        "humidity_pct": current["relative_humidity_2m"],
        "wind_speed_kmh": current["wind_speed_10m"],
        "conditions": _WMO.get(current["weather_code"], "unknown"),
    }


# --------------------------------------------------------------------------- #
# Tool 2: web_search (DuckDuckGo via the `ddgs` package — no API key needed)
# --------------------------------------------------------------------------- #


class WebSearchArgs(BaseModel):
    query: str = Field(description="The search query.")
    max_results: int = Field(default=5, ge=1, le=10, description="How many results to return.")


async def web_search(args: WebSearchArgs) -> dict[str, Any]:
    # ddgs is synchronous, so run it in a thread to keep the event loop free.
    def _search() -> list[dict[str, str]]:
        from ddgs import DDGS

        with DDGS() as ddgs:
            return list(ddgs.text(args.query, max_results=args.max_results))

    try:
        hits = await asyncio.to_thread(_search)
    except Exception as exc:  # network/library hiccups shouldn't crash the agent
        return {"error": f"Web search failed: {exc}"}

    return {
        "query": args.query,
        "results": [
            {"title": h.get("title"), "url": h.get("href"), "snippet": h.get("body")}
            for h in hits
        ],
    }


# --------------------------------------------------------------------------- #
# Registry + schema generation + dispatch
# --------------------------------------------------------------------------- #


class Tool(BaseModel):
    model_config = {"arbitrary_types_allowed": True}

    name: str
    description: str
    args_model: type[BaseModel]
    func: Callable[[BaseModel], Awaitable[dict[str, Any]]]


TOOLS: dict[str, Tool] = {
    "get_weather": Tool(
        name="get_weather",
        description="Get the current weather conditions for a named city.",
        args_model=WeatherArgs,
        func=get_weather,  # type: ignore[arg-type]
    ),
    "web_search": Tool(
        name="web_search",
        description="Search the web for current information, facts, or news.",
        args_model=WebSearchArgs,
        func=web_search,  # type: ignore[arg-type]
    ),
}


def _to_responses_schema(tool: Tool) -> dict[str, Any]:
    """The Responses API expects flat function tools: {type, name, description, parameters}."""
    return {
        "type": "function",
        "name": tool.name,
        "description": tool.description,
        "parameters": tool.args_model.model_json_schema(),
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [_to_responses_schema(t) for t in TOOLS.values()]


async def dispatch(name: str, raw_args: dict[str, Any]) -> dict[str, Any]:
    """Validate raw JSON args with Pydantic, then run the matching tool."""
    if name not in TOOLS:
        return {"error": f"Unknown tool: {name}"}
    tool = TOOLS[name]
    with logfire.span("tool {name}", name=name, arguments=raw_args):
        args = tool.args_model.model_validate(raw_args)
        result = await tool.func(args)
        logfire.info("tool {name} result", name=name, result=result)
        return result
