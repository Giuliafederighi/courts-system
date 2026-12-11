"""Builds what the member screen shows: courts, queue with waits, and the wait for a newcomer."""

from datetime import datetime

from harmonia.rules import (
    ALL_COURTS,
    SCHEDULES,
    DayType,
    day_type_for,
    game_duration,
    is_queue_open,
    last_entry_at,
    queue_release_times,
    queue_waits,
    release_time,
    wait_if_arriving_now,
)
from harmonia.store import Store


def build_status(store: Store, now: datetime) -> dict:
    day_type = day_type_for(now.date(), store.holidays)
    schedule = SCHEDULES[day_type]
    queue_open = is_queue_open(now, day_type)
    occupations = store.occupations()
    queue = list(store.queue)

    waits: list[int | None] = [None] * len(queue)
    newcomer_wait: int | None = None
    if queue_open:
        releases = queue_release_times(now, occupations, day_type)
        durations = [game_duration(day_type, group.match_type) for group in queue]
        last_entry = last_entry_at(now, day_type)
        waits = queue_waits(now, releases, durations, last_entry)
        newcomer_wait = wait_if_arriving_now(now, releases, durations, last_entry)

    return {
        "now": now,
        "day_type": day_type,
        "queue": {
            "open": queue_open,
            "opens": schedule.opens,
            "last_entry": schedule.last_entry,
            "closes": schedule.closes,
            "wait_if_arriving_now": newcomer_wait,
            "groups": [
                {
                    "id": group.id,
                    "position": position,
                    "players": list(group.players),
                    "match_type": group.match_type,
                    "joined_at": group.joined_at,
                    "wait_minutes": wait,
                }
                for position, (group, wait) in enumerate(zip(queue, waits, strict=True), start=1)
            ],
        },
        "courts": [_court_status(store, court, day_type) for court in sorted(ALL_COURTS)],
    }


def _court_status(store: Store, court: int, day_type: DayType) -> dict:
    in_queue = court in SCHEDULES[day_type].courts
    state = store.courts.get(court)
    if state is None:
        return {
            "court": court,
            "status": "free",
            "label": "",
            "in_queue": in_queue,
            "start": None,
            "release": None,
        }
    occupation = state.occupation
    return {
        "court": court,
        "status": occupation.activity,
        "label": state.label,
        "in_queue": in_queue,
        "start": occupation.start,
        "release": release_time(occupation, day_type),
    }
