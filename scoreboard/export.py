"""The board's numbers as `assets/stats.json`, for other pages to read.

Counts, dates and language proportions only: nothing that names a repo, an org
or a commit. The portfolio's summit phone fetches this file.

`VOLATILE_KEYS` mirror the SVG rule: the visitors count, its date and the
run date never count as a change by themselves.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from .models import BoardData, BoardStats, Split
from .stats import last_12_months_grid, merge_calendars

SCHEMA_VERSION = 1
VOLATILE_KEYS = ("as_of", "visitors", "visitors_as_of")


def _split(s: Split) -> dict:
    return {"total": s.total, "personal": s.personal, "work": s.work}


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _all_languages(data: BoardData) -> list[dict]:
    """Every language on the board, not just the top few, with one-decimal percents.

    Same byte pool as the board's `languages` (work bytes only when the scope is
    combined). Ties break alphabetically, like `language_shares`.
    """
    merged: dict[str, int] = {}
    sides = [data.personal.languages]
    if data.languages_scope == "combined" and data.work:
        sides.append(data.work.languages)
    for side in sides:
        for name, size in (side or {}).items():
            if size > 0:
                merged[name] = merged.get(name, 0) + size
    total = sum(merged.values())
    ranked = sorted(merged.items(), key=lambda item: (-item[1], item[0]))
    return [{"name": n, "pct": round(100 * size / total, 1)} for n, size in ranked] if total else []


def _calendar_extras(data: BoardData) -> dict:
    """Weekly series and busiest/average figures over the same 53-week window as the board."""
    merged = merge_calendars(data.personal.calendar, data.work.calendar if data.work else {})
    grid, _ = last_12_months_grid(merged, data.today)
    this_sunday = data.today - timedelta(days=(data.today.weekday() + 1) % 7)
    first_sunday = this_sunday - timedelta(weeks=len(grid) - 1)

    weekly = [sum(c for c in col if c is not None) for col in grid]
    days = [(first_sunday + timedelta(weeks=w, days=d), c)
            for w, col in enumerate(grid) for d, c in enumerate(col) if c is not None]
    active = [(day, c) for day, c in days if c > 0]

    busiest_day = max(active, key=lambda dc: (dc[1], dc[0]), default=None)
    busiest_week = max(range(len(weekly)), key=lambda w: (weekly[w], w), default=None)
    window = len(days)
    return {
        "weekly": weekly,
        "busiest_day": {"date": _iso(busiest_day[0]), "count": busiest_day[1]} if busiest_day else None,
        "busiest_week": ({"start": _iso(first_sunday + timedelta(weeks=busiest_week)),
                          "count": weekly[busiest_week]}
                         if busiest_week is not None and weekly[busiest_week] > 0 else None),
        "active_days": {"count": len(active),
                        "pct": round(100 * len(active) / window) if window else 0},
        "avg_per_active_day": round(sum(c for _, c in active) / len(active), 1) if active else 0,
    }


def build_export(data: BoardData, stats: BoardStats) -> dict:
    out = {
        "v": SCHEMA_VERSION,
        "as_of": data.today.isoformat(),
        "work_available": stats.work_available,
        "all_time_work_available": stats.all_time_work_available,
        "year": {"total": stats.year_total, "personal": stats.year_personal,
                 "work": stats.year_work},
        "streak": {"current": stats.current_streak, "best": stats.best_streak,
                   "best_end": _iso(stats.best_streak_end),
                   "window_only": stats.best_streak_window_only},
        "all_time": {"commits": _split(stats.all_time.commits),
                     "pull_requests": _split(stats.all_time.pull_requests),
                     "reviews": _split(stats.all_time.reviews)},
        "stars": stats.stars,
        "languages": [{"name": n, "pct": p} for n, p in stats.languages],
        "languages_all": _all_languages(data),
        "languages_scope": stats.languages_scope,
        "visitors": stats.visitors,
        "visitors_as_of": _iso(stats.visitors_as_of),
    }
    out.update(_calendar_extras(data))
    return out


def dump(export: dict) -> str:
    return json.dumps(export, indent=1, sort_keys=True) + "\n"


def strip_volatile_json(text: str) -> str:
    """The export without its volatile keys, re-serialised for comparison."""
    try:
        obj = json.loads(text)
    except ValueError:
        return text
    if isinstance(obj, dict):
        for key in VOLATILE_KEYS:
            obj.pop(key, None)
    return dump(obj)
