"""One recommendation engine, using preferences, encounter outcomes, and file dates."""

import random
from datetime import datetime, timezone
from typing import Any


TOO_SOON_HOURS = 120
NOT_IN_MOOD_HOURS = 72
# Recently added or edited files share a part of all picks until they are opened.
RECENT_DAYS = 30
RECENT_SHARE = 0.25
NEWEST_BOOST = 3.0


def elapsed_hours(value: str | None, now: datetime) -> float:
    if not value:
        return float("inf")
    return max(0.0, (now - datetime.fromisoformat(value)).total_seconds() / 3600)


def compute_weight(media: dict[str, Any], now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    weight = 4.0 if media["favorite"] else 1.0
    weight *= 1.0 + 0.25 * min(media.get("enjoyed_count", 0), 5)
    # Halve per response, with only a floating-point bound for extreme counts.
    weight *= 2.0 ** -min(media["less_often_count"], 1022)
    # A reported enjoyable viewing needs breathing room; a launch is not a view.
    hours = elapsed_hours(media.get("last_enjoyed_at"), now)
    weight *= min(1.0, max(0.08, hours / 24))
    # Unrated offers receive only a brief repeat penalty, never a viewing count.
    hours = elapsed_hours(media.get("last_offered_at"), now)
    weight *= min(1.0, max(0.1, hours / (5 / 60)))
    return weight


def recent_boost(media: dict[str, Any], now: datetime) -> float:
    """Fade from NEWEST_BOOST to 1 over the recent window; 0 means no priority."""
    changed = media.get("file_changed_at")
    age_days = elapsed_hours(changed, now) / 24
    if age_days >= RECENT_DAYS:
        return 0.0
    # Only an opening after the latest change uses up the priority.
    used = media.get("recent_priority_used_at")
    if used and datetime.fromisoformat(used) >= datetime.fromisoformat(changed):
        return 0.0
    return NEWEST_BOOST - (NEWEST_BOOST - 1) * age_days / RECENT_DAYS


def pick_weighted(media: list[dict[str, Any]], now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    eligible = [
        item
        for item in media
        if not item["not_for_me"]
        and elapsed_hours(item.get("last_too_soon_at"), now) >= TOO_SOON_HOURS
        and elapsed_hours(item.get("last_not_in_mood_at"), now) >= NOT_IN_MOOD_HOURS
    ]
    if not eligible:
        raise ValueError("No clips fit right now. Try Explore or wait for a cooldown to expire.")
    pool = [(item, compute_weight(item, now)) for item in eligible]
    # A fixed share stays predictable whatever the library size or number of new files.
    recent = [(item, weight * boost) for item, weight in pool if (boost := recent_boost(item, now))]
    if recent and random.random() < RECENT_SHARE:
        pool = recent
    items, weights = zip(*pool)
    return random.choices(items, weights=weights, k=1)[0]
