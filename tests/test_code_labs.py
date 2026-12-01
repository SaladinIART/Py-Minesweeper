import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from faultfield import api, tasks
from faultfield.game import Game
from faultfield.labs import LOGIC_LEVELS, logic_config
from faultfield.museum import EXHIBITS, run_exhibit
from faultfield.tasks import TASKS, run_task

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("task", list(TASKS))
def test_starter_fails_and_solution_passes(task):
    bad, good = run_task(task, TASKS[task]["starter"]), run_task(task, TASKS[task]["solution"])
    assert not bad["passed"] and not any(t["name"] == "load" for t in bad["tests"])
    assert good["passed"], good["tests"]
    assert len(good["tests"]) >= 3


@pytest.mark.parametrize("code", ["def (", "x = 1", "raise ValueError('a')", "def neighbours(*a): return 5",
                                  "def neighbours(*a): return 1/0", "def neighbours(*a): return None"])
def test_bad_student_code_is_reported_not_raised(code):
    out = run_task("1", code)
    assert not out["passed"] and json.dumps(out)


def test_error_names_the_students_line():
    note = run_task("1", "def neighbours(*a):\n    x = 1\n    return 1 / 0\n")["tests"][0]["note"]
    assert "ZeroDivisionError" in note and "line 3" in note


@pytest.mark.parametrize("name", list(EXHIBITS))
def test_bug_fails_and_fix_passes(name):
    assert not run_exhibit(name, EXHIBITS[name]["buggy"])["passed"]
    good = run_exhibit(name, EXHIBITS[name]["fixed"])
    assert good["passed"], good["tests"]


def test_museum_has_enough_exhibits_and_real_sources():
    assert len(EXHIBITS) >= 6
    for e in EXHIBITS.values():
        file, text, line = e["legacy"]
        assert text in (ROOT / "legacy" / file).read_text().splitlines()[line - 1]


def test_deleting_everything_does_not_pass():
    for name in EXHIBITS:
        assert not run_exhibit(name, "")["passed"]


def test_bots_rank_as_expected():
    wins = {n: api.bot_baseline("PRACTICE", n)["wins"] for n in tasks.BOTS}
    assert wins["random"] < wins["rule"] < wins["probability"]


def test_bot_match_only_sends_the_view():
    out = api.bot_open("X", 0)
    assert set(out) == {"view", "faults", "status"} and out["status"] == "playing"
    faults = api._bot_game.board.faults
    assert all(out["view"][r][c] is None for r, c in faults)
    for cell in ([99, 0], [4, 4], "ab", [0.5, 1], None):
        assert api.bot_step(cell)["legal"] is False


def test_bot_package_has_no_board_code():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_engine.py")], check=True, capture_output=True)
    names = set(zipfile.ZipFile(ROOT / "web" / "bot.zip").namelist())
    assert names == {f"faultfield/{n}.py" for n in ("__init__", "grid", "probability", "tasks", "museum")}
    text = "".join(zipfile.ZipFile(ROOT / "web" / "bot.zip").read(n).decode() for n in names)
    assert "SplitMix64" not in text and "make_board" not in text


def test_api_reports_errors_as_data():
    call = lambda op, *a: json.loads(api.call(op, json.dumps(a)))  # noqa: E731
    assert call("nope")["ok"] is False
    assert call("game_new", 0, 0, 0, "x")["ok"] is False
    state = call("game_new", 9, 9, 10, "x", [4, 4])["data"]
    assert state["faults"] is None and state["status"] == "playing"
    assert call("game_move", state["save"], "inspect", [99, 0])["ok"] is False
    assert call("chances", state["view"], 10)["ok"]
    assert call("show", "logic", "bad code!", "class")["ok"] is False


@pytest.mark.parametrize("item", list(LOGIC_LEVELS))
def test_hints_alone_finish_every_logic_level(item):
    """Following each hint (open what is safe, flag what is faulty) always reaches a win."""
    state = api.game_state(Game(logic_config("X", item)))
    for _ in range(200):
        if state["status"] != "playing":
            break
        step = api.hint(state["save"])
        for cell in step["safe"]:
            if state["status"] == "playing":
                state = api.game_move(state["save"], "inspect", cell)
        for cell in step["faulty"]:
            if state["status"] == "playing" and state["view"][cell[0]][cell[1]] is None:
                state = api.game_move(state["save"], "flag", cell)
    assert state["status"] == "won"
