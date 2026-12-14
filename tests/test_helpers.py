"""The small pure functions in helpers.py: tidying a URL and checking what Crafty sends."""

import pytest

from custom_components.crafty_controller.helpers import (
    flag,
    parse_server,
    port,
    server_path,
    tidy_url,
    valid_server_id,
    version,
)

from .conftest import fixture_json


@pytest.mark.parametrize(
    ("typed", "tidied"),
    [
        ("  https://crafty.lan:8443/ ", "https://crafty.lan:8443"),
        ("crafty.lan:8443", "https://crafty.lan:8443"),
        ("http://192.168.1.10:8000", "http://192.168.1.10:8000"),
    ],
)
def test_tidy_url(typed: str, tidied: str) -> None:
    """Spaces and a trailing slash go, and https:// is assumed."""
    assert tidy_url(typed) == tidied


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("6f1c2a9e-4b7d-4e2a-9c1f-0a5b8e3d7c21", "6f1c2a9e-4b7d-4e2a-9c1f-0a5b8e3d7c21"),
        (7, "7"),
        (True, None),
        ("../../servers", None),
        ("a b", None),
        ("x" * 65, None),
        (None, None),
    ],
)
def test_valid_server_id(value, expected) -> None:
    """Only IDs shaped like Crafty's (a UUID or a number) are taken."""
    assert valid_server_id(value) == expected


def test_server_path() -> None:
    """A valid ID builds the path; anything else raises ValueError before a request is made."""
    assert server_path("7", "action", "start_server") == "/servers/7/action/start_server"
    with pytest.raises(ValueError):
        server_path("../7", "stats")


def test_flag_and_port() -> None:
    """Only True or "True" is on; ports must be 1 to 65535."""
    assert [flag(value) for value in (True, "True", "true", 1, "yes", None)] == [True, True, False, False, False, False]
    assert [port(value) for value in (25565, "25565", "abc", 0, 70000, True, None)] == [25565, 25565] + [None] * 5


def test_parse_recorded_reply() -> None:
    """A server list and stats recorded from a real Crafty give the record the entities read."""
    server = fixture_json("servers.json")["data"][0]
    record = parse_server(server["server_id"], server, fixture_json("stats.json"))
    assert record == {
        "name": "Survival",
        "type": "minecraft-java",
        "version": "Paper 1.21.10",
        "port": 25565,
        "running": True,
        "online": True,
    }


def test_parse_odd_values() -> None:
    """Missing, odd and over-long values become safe defaults."""
    record = parse_server("s1", {"server_name": "  " + "N" * 300, "type": 5}, fixture_json("stats_odd_types.json"))
    assert record == {"name": "N" * 100, "type": None, "version": None, "port": None, "running": False, "online": False}
    assert parse_server("s1", {"server_name": 12345}, {})["name"] == "s1"


@pytest.mark.parametrize(
    ("reported", "expected"),
    [
        ("Paper 1.21.10", "Paper 1.21.10"),
        (" 1.21 ", "1.21"),
        ("False", None),
        ("None", None),
        ("", None),
        (False, None),
        (121, None),
        ("V" * 80, "V" * 50),
    ],
)
def test_version(reported, expected) -> None:
    """A version Crafty reports is kept; its "False" placeholder, odd types and empty strings count as none."""
    assert version(reported) == expected
