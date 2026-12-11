"""Court rotation rules: when each court frees up and how long each queued group waits.

Pure functions: no database, no web, no clock. The caller passes `now`, which makes every
rule testable with fixed times.

Club rules for the Single Queue:
- Single Queue ("Fila Única") only runs in the morning:
  weekdays 6:30-12:00 on courts 1-9; weekends/holidays 7:30-14:00 on courts 1-7,
  with 13:00 as the last entry. Outside the window there is no estimate (first come,
  first served at the court gate, or evening reservations in the Meu Harmonia app).
- Time on court: weekdays 1h for any game; weekends/holidays 1h singles, 1h30 doubles.
- A lesson, reservation or tournament holds its court until its end time.
- A closed court (rain, lightning) has no known release time and is left out of estimates.
- The app never adds anyone to the queue: joining requires a player present (club rule).

Known limitations (documented, not handled yet):
- A reservation that starts later (e.g. 10:30) does not block a court that frees earlier.
- Court 1 is adults-only and kids 10-14 cannot play with adults;
  the estimate assumes any group can take any queue court.
- Weekday last entry is assumed to be 12:00 (no earlier cut-off is defined).
- The 5-minute arrival tolerance is not modeled.
"""

import heapq
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum


class DayType(StrEnum):
    WEEKDAY = "weekday"
    WEEKEND_OR_HOLIDAY = "weekend_or_holiday"  # includes holiday bridges ("emendas")


class MatchType(StrEnum):
    SINGLES = "singles"
    DOUBLES = "doubles"


class Activity(StrEnum):
    GAME = "game"
    LESSON = "lesson"
    RESERVATION = "reservation"  # includes tournaments
    CLOSED = "closed"  # rain or lightning


@dataclass(frozen=True)
class QueueSchedule:
    opens: time
    last_entry: time
    closes: time
    courts: frozenset[int]


SCHEDULES = {
    DayType.WEEKDAY: QueueSchedule(
        opens=time(6, 30),
        last_entry=time(12, 0),
        closes=time(12, 0),
        courts=frozenset(range(1, 10)),
    ),
    DayType.WEEKEND_OR_HOLIDAY: QueueSchedule(
        opens=time(7, 30),
        last_entry=time(13, 0),
        closes=time(14, 0),
        courts=frozenset(range(1, 8)),
    ),
}

ALL_COURTS = frozenset(range(1, 10))


def day_type_for(day: date, holidays: frozenset[date] = frozenset()) -> DayType:
    """Saturday, Sunday or a listed holiday/bridge day counts as a weekend."""
    if day.weekday() >= 5 or day in holidays:
        return DayType.WEEKEND_OR_HOLIDAY
    return DayType.WEEKDAY


def game_duration(day_type: DayType, match_type: MatchType) -> timedelta:
    """Maximum time on court through the Single Queue."""
    if day_type is DayType.WEEKEND_OR_HOLIDAY and match_type is MatchType.DOUBLES:
        return timedelta(hours=1, minutes=30)
    return timedelta(hours=1)


@dataclass(frozen=True)
class CourtOccupation:
    """What is happening on one court right now."""

    court: int
    activity: Activity
    start: datetime
    end: datetime | None = None  # lessons and reservations need it; games use the duration rule
    match_type: MatchType = MatchType.SINGLES  # only meaningful for games

    def __post_init__(self) -> None:
        if self.court not in ALL_COURTS:
            raise ValueError(f"Court {self.court} does not exist (courts are 1-9)")
        if self.activity in (Activity.LESSON, Activity.RESERVATION) and self.end is None:
            raise ValueError(f"Court {self.court}: a {self.activity} needs an end time")
        if self.end is not None and self.end <= self.start:
            raise ValueError(f"Court {self.court}: end must be after start")


def expected_exit(start: datetime, day_type: DayType, match_type: MatchType) -> datetime:
    """When a game that started at `start` should leave the court."""
    return start + game_duration(day_type, match_type)


def release_time(occupation: CourtOccupation, day_type: DayType) -> datetime | None:
    """When the court becomes available for the queue; None if unknown (closed court)."""
    if occupation.activity is Activity.GAME:
        return expected_exit(occupation.start, day_type, occupation.match_type)
    return occupation.end


def is_queue_open(now: datetime, day_type: DayType) -> bool:
    schedule = SCHEDULES[day_type]
    return schedule.opens <= now.time() < schedule.closes


def queue_release_times(
    now: datetime, occupations: list[CourtOccupation], day_type: DayType
) -> list[datetime]:
    """One release time per queue court: `now` if free, skipped if closed or unknown."""
    by_court: dict[int, CourtOccupation] = {}
    for occupation in occupations:
        if occupation.court in by_court:
            raise ValueError(f"Court {occupation.court} has two occupations at once")
        by_court[occupation.court] = occupation

    releases = []
    for court in sorted(SCHEDULES[day_type].courts):
        occupation = by_court.get(court)
        if occupation is None:
            releases.append(now)
            continue
        frees_at = release_time(occupation, day_type)
        if frees_at is not None:
            releases.append(frees_at)
    return releases


def minutes_until(now: datetime, moment: datetime) -> int:
    """Whole minutes from `now` until `moment`, never negative.

    Rounds up, so the app never promises a shorter wait than the real one
    (4 min 30 s shows as 5 minutes).
    """
    seconds = (moment - now).total_seconds()
    return max(math.ceil(seconds / 60), 0)


def queue_waits(
    now: datetime,
    release_times: list[datetime],
    group_durations: list[timedelta],
    last_entry: datetime | None = None,
) -> list[int | None]:
    """Wait in minutes for each queued group, first group first.

    The group at position n takes the n-th court to free up; that court frees up again after
    that group's own game (`group_durations[n]`), so the 10th group waits for a court to cycle.
    A wait is None when the group cannot get on court through the queue: every queue court is
    closed, or its turn would come after `last_entry`.
    """
    if not release_times:
        return [None] * len(group_durations)

    next_free = list(release_times)
    heapq.heapify(next_free)  # always gives back the earliest release time
    waits: list[int | None] = []
    for duration in group_durations:
        frees_at = heapq.heappop(next_free)
        starts_at = max(frees_at, now)  # an overdue court is taken now, not in the past
        if last_entry is not None and starts_at > last_entry:
            waits.append(None)
            heapq.heappush(next_free, frees_at)  # court was not used by this group
            continue
        waits.append(minutes_until(now, starts_at))
        heapq.heappush(next_free, starts_at + duration)
    return waits


def wait_if_arriving_now(
    now: datetime,
    release_times: list[datetime],
    group_durations: list[timedelta],
    last_entry: datetime | None = None,
) -> int | None:
    """Wait for someone who joins the end of the current queue.

    Their own game length does not change their wait, so any duration works for them.
    """
    ahead_and_self = [*group_durations, timedelta(0)]
    return queue_waits(now, release_times, ahead_and_self, last_entry)[-1]


def last_entry_at(now: datetime, day_type: DayType) -> datetime:
    return datetime.combine(now.date(), SCHEDULES[day_type].last_entry)
