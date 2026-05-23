from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")


def _get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None

    try:
        from groq import Groq

        return Groq(api_key=api_key)
    except Exception:
        return None


def _safe_json_loads(text: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return {}


def _to_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().lower()
    if not text:
        return default
    text = text.replace(",", "")
    lakh_match = re.search(r"([0-9]*\.?[0-9]+)\s*(?:lakh|lakhs|lac)", text)
    if lakh_match:
        return int(float(lakh_match.group(1)) * 100000)
    thousand_match = re.search(r"([0-9]*\.?[0-9]+)\s*(?:k|thousand)", text)
    if thousand_match:
        return int(float(thousand_match.group(1)) * 1000)
    currency_match = re.search(r"(?:inr|rs\.?|rupees?)\s*([0-9]+(?:\.[0-9]+)?)", text)
    if currency_match:
        return int(float(currency_match.group(1)))
    numeric_match = re.search(r"[0-9]+(?:\.[0-9]+)?", text)
    if numeric_match:
        return int(float(numeric_match.group(0)))
    return default


def _normalize_preferences(value: Any, query: str) -> List[str]:
    if isinstance(value, list):
        preferences = [str(item).strip() for item in value if str(item).strip()]
        if preferences:
            return preferences[:8]
    elif isinstance(value, str) and value.strip():
        pieces = [piece.strip() for piece in re.split(r"[,;/]", value) if piece.strip()]
        if pieces:
            return pieces[:8]

    lower_query = query.lower()
    candidate_preferences = [
        "beach",
        "water sports",
        "honeymoon",
        "family",
        "adventure",
        "luxury",
        "shopping",
        "spa",
        "island tour",
        "cultural experiences",
        "nightlife",
        "trekking",
        "sightseeing",
        "candlelight dinner",
    ]
    inferred = [item for item in candidate_preferences if item in lower_query]
    return inferred or ["flexible"]


def _extract_destination(query: str, payload: Dict[str, Any]) -> str:
    if isinstance(payload.get("destination"), str) and payload["destination"].strip():
        return payload["destination"].strip()

    known_destinations = [
        "Bali",
        "Dubai",
        "Maldives",
        "Goa",
        "Singapore",
        "Phuket",
        "Thailand",
        "Sri Lanka",
        "Kerala",
        "Paris",
        "Switzerland",
        "Japan",
        "Vietnam",
        "Turkey",
        "Indonesia",
    ]
    for destination in known_destinations:
        if re.search(rf"\b{re.escape(destination)}\b", query, flags=re.IGNORECASE):
            return destination

    match = re.search(
        r"(?:to|in|for|at)\s+([A-Z][A-Za-z\s-]{1,40}?)(?:\s+(?:trip|tour|holiday|package|under|within|with|including|in|on|for)\b|[.,!?]|$)",
        query,
    )
    if match:
        return match.group(1).strip().title()

    return "Unknown Destination"


def _destination_in_query(destination: str, query: str) -> bool:
    if not destination or not query:
        return False
    escaped = re.escape(destination.strip())
    return re.search(rf"\b{escaped}\b", query, flags=re.IGNORECASE) is not None


def _extract_duration(query: str, payload: Dict[str, Any]) -> int:
    duration = _to_int(payload.get("duration"), 0)
    if duration > 0:
        return max(1, duration)

    match = re.search(r"(\d+)\s*[- ]?day", query, flags=re.IGNORECASE)
    if match:
        return max(1, int(match.group(1)))

    return 3


def _extract_budget(query: str, payload: Dict[str, Any]) -> int:
    budget = _to_int(payload.get("budget"), 0)
    if budget > 0:
        return budget

    query_match = re.search(
        r"(?:under|within|budget of|budget|around|upto|up to)\s+(.+?)(?:\s+(?:including|with|for|and|plus)\b|[;!?]|$)",
        query,
        flags=re.IGNORECASE,
    )
    if query_match:
        parsed = _to_int(query_match.group(1), 0)
        if parsed > 0:
            return parsed

    return 0


def _classify_lead(lead: Dict[str, Any]) -> Dict[str, Any]:
    budget = int(lead.get("budget") or 0)
    trip_type = str(lead.get("trip_type") or "leisure").lower()

    if budget >= 200000:
        budget_category = "premium"
    elif budget >= 100000:
        budget_category = "mid-range"
    elif budget > 0:
        budget_category = "budget"
    else:
        budget_category = "unknown"

    if trip_type in {"honeymoon", "luxury", "premium"} or budget_category == "premium":
        priority = "high"
        conversion_score = 90
    elif budget_category == "mid-range":
        priority = "medium"
        conversion_score = 75
    else:
        priority = "medium"
        conversion_score = 65

    return {
        "budget_category": budget_category,
        "priority": priority,
        "conversion_score": conversion_score,
        "trip_type": trip_type,
    }


def _heuristic_parse(query: str) -> Dict[str, Any]:
    lead = {
        "destination": _extract_destination(query, {}),
        "duration": _extract_duration(query, {}),
        "budget": _extract_budget(query, {}),
        "preferences": _normalize_preferences(None, query),
    }

    lower_query = query.lower()
    trip_type_patterns = {
        "honeymoon": "honeymoon",
        "family": "family",
        "adventure": "adventure",
        "luxury": "luxury",
        "business": "business",
        "solo": "solo",
    }
    for keyword, trip_type in trip_type_patterns.items():
        if keyword in lower_query:
            lead["trip_type"] = trip_type
            break
    else:
        lead["trip_type"] = "leisure"

    month_match = re.search(
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\b",
        query,
        flags=re.IGNORECASE,
    )
    if month_match:
        lead["travel_month"] = month_match.group(1).title()

    return lead


def parse_lead(query: str) -> dict:
    payload: Dict[str, Any] = {}
    client = _get_groq_client()

    if client is not None:
        prompt = (
            "Extract travel lead data from the user query. Return strict JSON only with keys: "
            "destination, duration, budget, preferences, trip_type, travel_month. "
            "destination must be a short place name. duration must be a number of days. "
            "budget must be a number in INR. preferences must be a list of short phrases.\n\n"
            f"User query: {query}"
        )
        try:
            response = client.chat.completions.create(
                model=DEFAULT_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=300,
            )
            content = response.choices[0].message.content or "{}"
            payload = _safe_json_loads(content)
        except Exception:
            payload = {}

    heuristic = _heuristic_parse(query)

    payload_destination = payload.get("destination") if payload else None
    if isinstance(payload_destination, str) and _destination_in_query(payload_destination, query):
        destination = _extract_destination(query, payload)
    else:
        destination = heuristic["destination"]

    lead = {
        "destination": destination,
        "duration": _extract_duration(query, payload) if payload else heuristic["duration"],
        "budget": _extract_budget(query, payload) if payload else heuristic["budget"],
        "preferences": _normalize_preferences(payload.get("preferences") if payload else None, query),
        "trip_type": str(payload.get("trip_type") or heuristic.get("trip_type") or "leisure").strip().lower(),
    }

    travel_month = payload.get("travel_month") if payload else heuristic.get("travel_month")
    if isinstance(travel_month, str) and travel_month.strip():
        lead["travel_month"] = travel_month.strip().title()

    lead["classification"] = _classify_lead(lead)
    return lead


def _fallback_itinerary(lead: dict, rag_context: str) -> str:
    destination = lead.get("destination") or "your destination"
    duration = max(1, int(lead.get("duration") or 1))
    preferences = lead.get("preferences") or []
    if isinstance(preferences, str):
        preferences = [item.strip() for item in re.split(r"[,;/]", preferences) if item.strip()]
    if not isinstance(preferences, list):
        preferences = [str(preferences)]

    context_lines = [line.strip() for line in rag_context.splitlines() if line.strip()]
    days = [
        "Airport pickup, hotel check-in, and a relaxed evening orientation",
        "Core sightseeing with local food and market exploration",
        "Experience day focused on the lead's top preferences",
        "Full-day excursion or island tour with scenic stops",
        "Leisure day with optional add-ons and shopping",
        "Departure preparation and airport transfer",
    ]

    itinerary_lines: List[str] = []
    for day_index in range(duration):
        base_plan = days[day_index] if day_index < len(days) else "Flexible leisure time and optional sightseeing"
        if preferences:
            base_plan = f"{base_plan} | Focus: {', '.join(preferences[:3])}"
        if context_lines:
            base_plan = f"{base_plan} | RAG note: {context_lines[day_index % len(context_lines)]}"
        itinerary_lines.append(f"Day {day_index + 1}: {base_plan}.")

    return "\n".join(itinerary_lines)


def generate_itinerary(lead: dict, rag_context: str) -> str:
    client = _get_groq_client()

    if client is not None:
        prompt = (
            "Create a concise day-wise travel itinerary. Use one short paragraph per day. "
            "Keep the plan practical, aligned with the destination, duration, budget, and preferences. "
            "Use the provided knowledge context where relevant. Return plain text only.\n\n"
            f"Lead data: {json.dumps(lead, ensure_ascii=True)}\n\n"
            f"Knowledge context: {rag_context}\n\n"
            "Output format:\nDay 1: ...\nDay 2: ...\n"
        )
        try:
            response = client.chat.completions.create(
                model=DEFAULT_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.4,
                max_tokens=700,
            )
            content = (response.choices[0].message.content or "").strip()
            if content:
                return content
        except Exception:
            pass

    return _fallback_itinerary(lead, rag_context)
