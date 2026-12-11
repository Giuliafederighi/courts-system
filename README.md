# Courts System

A live court board for a tennis club with 9 clay courts. Members check from home who is on
each court, how long the queue is and roughly how long they would wait. The staff member who
runs the queue at the courts updates everything from a simple panel.

Today the queue is kept on paper at the courts, so a member only finds out how busy it is after
arriving at the club.

## What it does

- **Member screen** (`/`): status of every court (free, playing, lesson, reserved, closed for
  rain), the queue with an estimated wait per group, and the wait for someone arriving now.
  Large-text option, light/dark mode following the phone, refreshes every 30 seconds.
- **Staff panel** (`/staff`): add a group to the queue, move it onto a court, record lessons,
  reservations and closures, free a court. Protected by a shared access code.
- **The app never puts anyone in the queue.** Joining requires a player at the courts; the
  staff member records it.

## How the wait is estimated

The queue runs in the morning: weekdays 6:30–12:00 on courts 1–9, and weekends/holidays
7:30–14:00 on courts 1–7, with 13:00 as the last entry. Outside that window, courts are first
come, first served at the court gate or booked in the evening, and the app shows only who is on
each court.

1. Each queue court frees up at a known time: a game ends 1 hour after it started (weekends:
   1h singles, 1h30 doubles), and a lesson or reservation ends at its set time. A free court
   frees up now, and a court closed for rain is left out.
2. The n-th group in the queue takes the n-th court to free up. That court frees up again after
   that group's own game, which is how the 10th group waits for a court to cycle.
3. Waits are rounded up, so the app never promises less than the real wait. A group whose
   turn would come after the last entry gets "no estimate" instead of a number.

The rules are pure functions in [`src/harmonia/rules.py`](src/harmonia/rules.py): no clock, no
database. The current time is passed in, which keeps every rule testable with fixed times.

## Run it locally

Requires Python 3.12+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
STAFF_TOKEN=choose-a-code .venv/bin/uvicorn harmonia.api:app --app-dir src --reload
```

Open http://127.0.0.1:8000 for the member screen and http://127.0.0.1:8000/staff for the
staff panel (log in with the `STAFF_TOKEN` you chose).

## Tests

```bash
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

## Project layout

| Path | What it is |
|---|---|
| `src/harmonia/rules.py` | Queue rules: schedules, game length, release times, waits |
| `src/harmonia/store.py` | In-memory state changed by the staff member (pilot) |
| `src/harmonia/status.py` | Builds the member view from the state and the rules |
| `src/harmonia/api.py` | FastAPI endpoints and pages |
| `src/harmonia/web/` | Member screen and staff panel (HTML, no build step) |
| `design/sistema/tokens.css` | Design system: colors, type scale, large text, dark mode |
| `design/prototipo-fila/` | Static prototype of the member screen |
| `tests/` | pytest suite for the rules and the API |

## Limitations (pilot)

- State lives in memory and is lost when the server restarts; a database comes next.
- Members do not log in yet; access will go through the club's member login.
- Not modeled yet: reservations that start later in the morning, age restrictions on some
  courts, the 5-minute arrival tolerance.

UI text is in Portuguese (the club's language); code and docs are in English.
