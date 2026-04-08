import math
from typing import Any, Dict, List


def calculate_tournament(
    players: int,
    courts: int,
    daily_hours: float,
    avg_match_duration: int,
    planned_days: int,
    buffer_time: int = 15
) -> Dict[str, Any]:

    # ── Input validation ──────────────────────────────────
    if players < 2:
        raise ValueError("Players must be at least 2")
    if courts < 1:
        raise ValueError("Courts must be at least 1")
    if daily_hours <= 0:
        raise ValueError("Daily hours must be greater than 0")
    if avg_match_duration <= 0:
        raise ValueError("Match duration must be greater than 0")
    if planned_days < 1:
        raise ValueError("Planned days must be at least 1")

    # ── Core calculations ─────────────────────────────────
    total_matches             = players - 1
    effective_match           = avg_match_duration + buffer_time
    matches_per_court_per_day = (daily_hours * 60) / effective_match
    daily_capacity            = courts * matches_per_court_per_day
    estimated_days            = total_matches / daily_capacity
    matches_per_day           = daily_capacity
    total_hours               = (total_matches * avg_match_duration) / 60

    # ── Recommended courts ────────────────────────────────
    # minimum courts needed to finish within planned_days
    matches_needed_per_day = total_matches / planned_days
    recommended_courts     = math.ceil(
        matches_needed_per_day / matches_per_court_per_day
    )
    # never recommend less than what admin already has
    recommended_courts = max(recommended_courts, courts)

    # ── Risk level ────────────────────────────────────────
    if estimated_days <= planned_days * 0.8:
        risk = "Low"
    elif estimated_days <= planned_days:
        risk = "Manageable"
    elif estimated_days <= planned_days * 1.2:
        risk = "Tight"
    else:
        risk = "High"

    return {
    "total_matches":        total_matches,                        # already int, fine
    "total_playing_hours":  round(total_hours, 1),                # 1 decimal is correct
    "estimated_days":       math.ceil(estimated_days),            # always round UP
    "matches_per_day":      math.ceil(matches_per_day),           # always round UP
    "daily_capacity":       math.ceil(daily_capacity),            # always round UP, no decimal
    "recommended_courts":   recommended_courts,                   # already int, fine
    "risk_level":           risk,
    "planned_days":         planned_days,
    "courts":               courts
    }
