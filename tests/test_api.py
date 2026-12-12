from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from harmonia.api import app, get_now, get_store
from harmonia.store import Store

TOKEN = "test-token"
STAFF = {"X-Staff-Token": TOKEN}
THURSDAY_10H = datetime(2026, 12, 10, 10, 0)


@pytest.fixture
def clock():
    """A controllable clock: tests move time by assigning clock.now."""

    class Clock:
        now = THURSDAY_10H

    return Clock


@pytest.fixture
def client(monkeypatch, clock):
    monkeypatch.setenv("STAFF_TOKEN", TOKEN)
    store = Store()
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_now] = lambda: clock.now
    yield TestClient(app)
    app.dependency_overrides.clear()


def add_group(client, *players):
    response = client.post("/api/staff/queue", json={"players": list(players)}, headers=STAFF)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def start_game(client, court, *players):
    response = client.post(
        f"/api/staff/courts/{court}/game", json={"players": list(players)}, headers=STAFF
    )
    assert response.status_code == 201, response.text


# --- member view --------------------------------------------------------------------------


def test_empty_club_all_courts_free_and_no_wait(client):
    data = client.get("/api/status").json()
    assert data["queue"]["open"] is True
    assert data["queue"]["wait_if_arriving_now"] == 0
    assert [c["status"] for c in data["courts"]] == ["free"] * 9


def test_member_page_and_design_system_are_served(client):
    assert client.get("/").status_code == 200
    assert client.get("/staff").status_code == 200
    assert client.get("/static/sistema/tokens.css").status_code == 200


# --- staff access -------------------------------------------------------------------------


def test_staff_action_without_token_is_refused(client):
    response = client.post("/api/staff/queue", json={"players": ["Ana", "Bia"]})
    assert response.status_code == 401


def test_staff_action_with_wrong_token_is_refused(client):
    response = client.post(
        "/api/staff/queue", json={"players": ["Ana", "Bia"]}, headers={"X-Staff-Token": "x"}
    )
    assert response.status_code == 401


def test_staff_access_fails_loudly_when_token_not_configured(client, monkeypatch):
    monkeypatch.delenv("STAFF_TOKEN")
    response = client.post("/api/staff/check", headers=STAFF)
    assert response.status_code == 503


# --- validation ---------------------------------------------------------------------------


@pytest.mark.parametrize("players", [["Ana"], ["Ana", "Bia", "Caio"], ["Ana", "  "]])
def test_group_must_be_two_or_four_named_players(client, players):
    response = client.post("/api/staff/queue", json={"players": players}, headers=STAFF)
    assert response.status_code == 422


def test_court_ten_does_not_exist(client):
    response = client.post(
        "/api/staff/courts/10/game", json={"players": ["Ana", "Bia"]}, headers=STAFF
    )
    assert response.status_code == 404


def test_busy_court_cannot_take_another_game(client):
    start_game(client, 1, "Ana", "Bia")
    response = client.post(
        "/api/staff/courts/1/game", json={"players": ["Caio", "Duda"]}, headers=STAFF
    )
    assert response.status_code == 409


def test_lesson_needs_an_end_time(client):
    response = client.post(
        "/api/staff/courts/3/block", json={"activity": "lesson", "label": "Aula"}, headers=STAFF
    )
    assert response.status_code == 422


# --- the full flow ------------------------------------------------------------------------


def test_queue_waits_follow_the_rule(client, clock):
    # 9:10 and 9:20 games on courts 1-2; courts 3-9 blocked until 11:00 by a lesson... simplified:
    clock.now = datetime(2026, 12, 10, 9, 10)
    start_game(client, 1, "Ana", "Bia")
    clock.now = datetime(2026, 12, 10, 9, 20)
    start_game(client, 2, "Caio", "Duda")
    for court in range(3, 10):
        response = client.post(
            f"/api/staff/courts/{court}/block",
            json={"activity": "reservation", "label": "Torneio", "until": "12:00"},
            headers=STAFF,
        )
        assert response.status_code == 201
    clock.now = THURSDAY_10H
    add_group(client, "Eva", "Fabi")
    add_group(client, "Gil", "Hugo", "Ivo", "Juca")

    queue = client.get("/api/status").json()["queue"]
    assert [g["wait_minutes"] for g in queue["groups"]] == [10, 20]  # courts free 10:10, 10:20
    assert queue["wait_if_arriving_now"] == 70  # court 1 cycles: 10:10 + 1h


def test_group_goes_from_queue_to_court(client):
    group_id = add_group(client, "Eva", "Fabi")
    response = client.post(
        "/api/staff/courts/5/from-queue", json={"group_id": group_id}, headers=STAFF
    )
    assert response.status_code == 201
    data = client.get("/api/status").json()
    assert data["queue"]["groups"] == []
    court5 = data["courts"][4]
    assert court5["status"] == "game" and court5["label"] == "Eva e Fabi"
    assert court5["release"] == "2026-12-10T11:00:00"


def test_closed_court_and_freeing_a_court(client):
    client.post(
        "/api/staff/courts/4/block", json={"activity": "closed", "label": "Chuva"}, headers=STAFF
    )
    assert client.get("/api/status").json()["courts"][3]["status"] == "closed"
    assert client.delete("/api/staff/courts/4", headers=STAFF).status_code == 204
    assert client.get("/api/status").json()["courts"][3]["status"] == "free"


def test_no_estimate_in_the_afternoon(client, clock):
    clock.now = datetime(2026, 12, 10, 15, 0)
    add_group(client, "Eva", "Fabi")
    queue = client.get("/api/status").json()["queue"]
    assert queue["open"] is False
    assert queue["wait_if_arriving_now"] is None
    assert queue["groups"][0]["wait_minutes"] is None


def test_removing_unknown_group_is_not_found(client):
    assert client.delete("/api/staff/queue/nope", headers=STAFF).status_code == 404
