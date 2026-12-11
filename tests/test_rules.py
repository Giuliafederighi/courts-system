from datetime import date, datetime, timedelta

import pytest

from harmonia.rules import (
    Activity,
    CourtOccupation,
    DayType,
    MatchType,
    day_type_for,
    expected_exit,
    game_duration,
    is_queue_open,
    last_entry_at,
    minutes_until,
    queue_release_times,
    queue_waits,
    release_time,
    wait_if_arriving_now,
)

WEEKDAY, WEEKEND = DayType.WEEKDAY, DayType.WEEKEND_OR_HOLIDAY
SINGLES, DOUBLES = MatchType.SINGLES, MatchType.DOUBLES
ONE_HOUR, NINETY_MIN = timedelta(hours=1), timedelta(hours=1, minutes=30)


def at(hhmm: str, seconds: int = 0, day: int = 10) -> datetime:
    """10/12/2026 is a Thursday; 12/12/2026 is a Saturday."""
    hours, minutes = map(int, hhmm.split(":"))
    return datetime(2026, 12, day, hours, minutes, seconds)


NOW = at("10:00")

# The prototype's sample weekday: 7 games, 1 lesson until 11:00, 1 reservation until 12:00.
SAMPLE_COURTS = [
    CourtOccupation(1, Activity.GAME, at("09:10")),
    CourtOccupation(2, Activity.GAME, at("09:20")),
    CourtOccupation(3, Activity.LESSON, at("09:00"), at("11:00")),
    CourtOccupation(4, Activity.RESERVATION, at("10:00"), at("12:00")),
    CourtOccupation(5, Activity.GAME, at("09:45")),
    CourtOccupation(6, Activity.GAME, at("09:30")),
    CourtOccupation(7, Activity.GAME, at("09:05")),
    CourtOccupation(8, Activity.GAME, at("09:50")),
    CourtOccupation(9, Activity.GAME, at("09:40")),
]
SAMPLE_RELEASES = queue_release_times(NOW, SAMPLE_COURTS, WEEKDAY)


# --- day type and durations -----------------------------------------------------------------------


def test_thursday_is_weekday():
    assert day_type_for(date(2026, 12, 10)) is WEEKDAY


def test_saturday_is_weekend():
    assert day_type_for(date(2026, 12, 12)) is WEEKEND


def test_listed_holiday_counts_as_weekend():
    christmas = date(2026, 12, 25)  # a Friday
    assert day_type_for(christmas, holidays=frozenset({christmas})) is WEEKEND


@pytest.mark.parametrize(
    ("day_type", "match_type", "expected"),
    [
        (WEEKDAY, SINGLES, ONE_HOUR),
        (WEEKDAY, DOUBLES, ONE_HOUR),
        (WEEKEND, SINGLES, ONE_HOUR),
        (WEEKEND, DOUBLES, NINETY_MIN),
    ],
)
def test_game_duration(day_type, match_type, expected):
    assert game_duration(day_type, match_type) == expected


def test_expected_exit_crosses_midnight():
    assert expected_exit(at("23:30"), WEEKDAY, SINGLES) == datetime(2026, 12, 11, 0, 30)


def test_weekend_doubles_releases_after_ninety_minutes():
    game = CourtOccupation(2, Activity.GAME, at("08:00", day=12), match_type=DOUBLES)
    assert release_time(game, WEEKEND) == at("09:30", day=12)


# --- occupations and validation ---------------------------------------------------------------


def test_lesson_releases_at_its_end():
    lesson = CourtOccupation(3, Activity.LESSON, at("09:00"), at("11:00"))
    assert release_time(lesson, WEEKDAY) == at("11:00")


def test_closed_court_has_unknown_release():
    assert release_time(CourtOccupation(5, Activity.CLOSED, at("09:00")), WEEKDAY) is None


def test_lesson_without_end_is_rejected():
    with pytest.raises(ValueError, match="needs an end time"):
        CourtOccupation(3, Activity.LESSON, at("09:00"))


def test_end_before_start_is_rejected():
    with pytest.raises(ValueError, match="end must be after start"):
        CourtOccupation(4, Activity.RESERVATION, at("12:00"), at("10:00"))


def test_court_ten_does_not_exist():
    with pytest.raises(ValueError, match="does not exist"):
        CourtOccupation(10, Activity.GAME, at("09:00"))


def test_two_occupations_on_one_court_are_rejected():
    games = [
        CourtOccupation(1, Activity.GAME, at("09:00")),
        CourtOccupation(1, Activity.GAME, at("09:30")),
    ]
    with pytest.raises(ValueError, match="two occupations"):
        queue_release_times(NOW, games, WEEKDAY)


# --- which courts and hours belong to the queue ------------------------------------------------


def test_weekday_queue_uses_courts_one_to_nine():
    assert len(queue_release_times(NOW, [], WEEKDAY)) == 9


def test_weekend_queue_leaves_out_courts_eight_and_nine():
    saturday = at("10:00", day=12)
    kids_game = CourtOccupation(8, Activity.GAME, at("09:50", day=12))
    assert queue_release_times(saturday, [kids_game], WEEKEND) == [saturday] * 7


def test_free_courts_release_now_and_closed_courts_are_skipped():
    occupations = [CourtOccupation(1, Activity.CLOSED, at("08:00"))]
    releases = queue_release_times(NOW, occupations, WEEKDAY)
    assert len(releases) == 8 and set(releases) == {NOW}


@pytest.mark.parametrize(
    ("moment", "day_type", "expected"),
    [
        (at("06:29"), WEEKDAY, False),
        (at("06:30"), WEEKDAY, True),
        (at("11:59"), WEEKDAY, True),
        (at("12:00"), WEEKDAY, False),
        (at("07:29", day=12), WEEKEND, False),
        (at("13:59", day=12), WEEKEND, True),
        (at("14:00", day=12), WEEKEND, False),
    ],
)
def test_queue_window(moment, day_type, expected):
    assert is_queue_open(moment, day_type) is expected


def test_weekend_last_entry_is_one_pm():
    assert last_entry_at(at("10:00", day=12), WEEKEND) == at("13:00", day=12)


# --- minutes_until ----------------------------------------------------------------------------


def test_minutes_until_overdue_is_zero():
    assert minutes_until(NOW, at("09:50")) == 0


def test_minutes_until_rounds_up_partial_minutes():
    assert minutes_until(at("10:00", seconds=30), at("10:05")) == 5


# --- queue_waits: the club rule ---------------------------------------------------------------


def test_sample_day_queue_waits():
    # Courts free at 10:05, 10:10, 10:20, 10:30... the n-th group takes the n-th court.
    assert queue_waits(NOW, SAMPLE_RELEASES, [ONE_HOUR] * 4) == [5, 10, 20, 30]


def test_sample_day_wait_if_arriving_now():
    assert wait_if_arriving_now(NOW, SAMPLE_RELEASES, [ONE_HOUR] * 4) == 40


def test_arriving_to_empty_queue_waits_for_first_release():
    assert wait_if_arriving_now(NOW, SAMPLE_RELEASES, []) == 5


def test_overdue_court_is_taken_now_and_cycles_from_now():
    assert queue_waits(NOW, [at("09:50")], [ONE_HOUR, ONE_HOUR]) == [0, 60]


def test_groups_cycle_using_their_own_game_length():
    # Weekend, one court free now: a doubles group (1h30) then a singles group.
    saturday = at("10:00", day=12)
    waits = queue_waits(saturday, [saturday], [NINETY_MIN, ONE_HOUR, ONE_HOUR])
    assert waits == [0, 90, 150]


def test_turn_after_last_entry_gets_no_estimate():
    # Weekend, one court frees at 12:30; last entry 13:00.
    saturday = at("12:00", day=12)
    waits = queue_waits(
        saturday, [at("12:30", day=12)], [ONE_HOUR, ONE_HOUR], last_entry_at(saturday, WEEKEND)
    )
    assert waits == [30, None]


def test_all_queue_courts_closed_means_no_estimate():
    assert queue_waits(NOW, [], [ONE_HOUR, ONE_HOUR]) == [None, None]
    assert wait_if_arriving_now(NOW, [], []) is None


def test_input_order_of_courts_does_not_matter():
    shuffled = list(reversed(SAMPLE_RELEASES))
    assert queue_waits(NOW, shuffled, [ONE_HOUR] * 4) == [5, 10, 20, 30]


def test_caller_list_is_not_modified():
    releases = list(SAMPLE_RELEASES)
    queue_waits(NOW, releases, [ONE_HOUR] * 12)
    assert releases == SAMPLE_RELEASES
