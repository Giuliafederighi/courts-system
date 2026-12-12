"""In-memory state of the courts and the queue, changed only by the staff operator.

Pilot storage: everything lives in memory and is lost when the server restarts. A database
replaces this module later without changing `rules.py` or the API contract.
"""

import threading
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from harmonia.rules import ALL_COURTS, Activity, CourtOccupation, MatchType


class NotFoundError(KeyError):
    """A court or group the request refers to does not exist."""


class ConflictError(ValueError):
    """The request clashes with the current state (e.g. the court is already in use)."""


def match_type_for(players: tuple[str, ...]) -> MatchType:
    """Singles needs 2 players, doubles 4; the group must identify everyone."""
    if len(players) == 2:
        return MatchType.SINGLES
    if len(players) == 4:
        return MatchType.DOUBLES
    raise ValueError("A group has 2 players (singles) or 4 players (doubles)")


def clean_players(players: list[str]) -> tuple[str, ...]:
    names = tuple(name.strip() for name in players)
    if any(not name for name in names):
        raise ValueError("Every player needs a name")
    return names


@dataclass(frozen=True)
class Group:
    id: str
    players: tuple[str, ...]
    match_type: MatchType
    joined_at: datetime


@dataclass
class CourtState:
    occupation: CourtOccupation
    label: str  # who is playing, the teacher, the tournament...


@dataclass
class Store:
    courts: dict[int, CourtState] = field(default_factory=dict)
    queue: list[Group] = field(default_factory=list)
    holidays: frozenset[date] = frozenset()
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # --- queue ---

    def add_group(self, players: list[str], now: datetime) -> Group:
        names = clean_players(players)
        group = Group(str(uuid.uuid4()), names, match_type_for(names), now)
        with self._lock:
            self.queue.append(group)
        return group

    def remove_group(self, group_id: str) -> Group:
        with self._lock:
            group = self._find_group(group_id)
            self.queue.remove(group)
        return group

    # --- courts ---

    def start_game(self, court: int, players: list[str], now: datetime) -> CourtState:
        """Someone takes a court without going through the queue (e.g. afternoon)."""
        self._check_court(court)
        names = clean_players(players)
        occupation = CourtOccupation(court, Activity.GAME, now, match_type=match_type_for(names))
        with self._lock:
            return self._occupy(court, occupation, " e ".join(names))

    def start_game_from_queue(self, group_id: str, court: int, now: datetime) -> CourtState:
        """The next group gets on court: it leaves the queue and its time starts now."""
        self._check_court(court)
        with self._lock:
            group = self._find_group(group_id)
            occupation = CourtOccupation(court, Activity.GAME, now, match_type=group.match_type)
            state = self._occupy(court, occupation, " e ".join(group.players))
            self.queue.remove(group)
            return state

    def block_court(
        self, court: int, activity: Activity, label: str, start: datetime, end: datetime | None
    ) -> CourtState:
        """Lesson, reservation/tournament (with an end) or closed for rain (end optional)."""
        self._check_court(court)
        if activity is Activity.GAME:
            raise ValueError("Use start_game for games")
        occupation = CourtOccupation(court, activity, start, end)
        with self._lock:
            return self._occupy(court, occupation, label.strip())

    def free_court(self, court: int) -> None:
        with self._lock:
            self._check_court(court)
            if court not in self.courts:
                raise ConflictError(f"Court {court} is already free")
            del self.courts[court]

    def occupations(self) -> list[CourtOccupation]:
        with self._lock:
            return [state.occupation for state in self.courts.values()]

    # --- helpers (call with the lock held) ---

    def _occupy(self, court: int, occupation: CourtOccupation, label: str) -> CourtState:
        self._check_court(court)
        if court in self.courts:
            raise ConflictError(f"Court {court} is in use; free it first")
        state = CourtState(occupation, label)
        self.courts[court] = state
        return state

    def _find_group(self, group_id: str) -> Group:
        for group in self.queue:
            if group.id == group_id:
                return group
        raise NotFoundError(f"Group {group_id} is not in the queue")

    @staticmethod
    def _check_court(court: int) -> None:
        if court not in ALL_COURTS:
            raise NotFoundError(f"Court {court} does not exist (courts are 1-9)")
