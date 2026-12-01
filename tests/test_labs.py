import copy
import json
import random
from fractions import Fraction as F
from itertools import combinations

import pytest

from faultfield import labs
from faultfield.deduce import solve_without_guessing
from faultfield.game import Game
from faultfield.grid import neighbours
from faultfield.labs import ITEMS, check_repeats, mark, noisy_plant, show
from faultfield.noisy import Plant, noisy_probabilities, reading_chance, sensor_chance
from faultfield.probability import fault_probabilities
from faultfield.results import build, check, checksum, csv_cell, to_csv
from test_probability import random_view

CODES = ["PRACTICE", "PUMP-7", "dkm3a", "X"]


# --- logic ---


@pytest.mark.parametrize("item", list(labs.LOGIC_LEVELS))
def test_logic_level_needs_its_rule_and_no_guess(item):
    game = Game(labs.logic_config("X", item))
    assert game.status == "playing"
    assert solve_without_guessing(game) == labs.LOGIC_LEVELS[item][4]


@pytest.mark.parametrize("code", CODES)
def test_logic_class_puzzle_is_solvable_and_shared(code):
    config = labs.logic_config(code, "class")
    assert config == labs.logic_config(code.lower(), "class")
    assert solve_without_guessing(Game(config))


def solved_logic(code, item):
    game = Game(labs.logic_config(code, item))
    solve_without_guessing(game)
    return {"save": game.save(), "hints": 0, "tries": 1}


def test_logic_marking():
    good = solved_logic("X", "3")
    assert mark("logic", "X", "3", good)["points"] == 100
    assert mark("logic", "X", "3", {**good, "hints": 2, "tries": 2})["points"] == 80
    game = Game(labs.logic_config("X", "3"))
    game.inspect(min(game.board.faults))
    assert mark("logic", "X", "3", {"save": game.save()}) == {
        "points": 0, "done": False, "guesses": 1, "hints": 0, "tries": 1,
    }
    with pytest.raises(ValueError):
        mark("logic", "X", "4", good)  # another level's board


# --- prediction ---


def test_brier_score_matches_hand_worked_example():
    # 70 % and it happened: 0.3² = 0.09. 20 % and it did not: 0.2² = 0.04. Mean 0.065.
    s = labs.forecast_score([70, 20], [F(1, 2), F(1, 4)], [True, False])
    assert s["brier"] == pytest.approx(0.065)
    assert [r["gap"] for r in s["rows"]] == pytest.approx([0.2, 0.05])
    assert s["points"] == 75  # mean gap 0.125 of 0.5


def test_calibration_matches_hand_worked_example():
    bands = labs.calibration([(10, False), (10, True), (90, True), (100, True), (80, False)])
    assert bands[0] == {"low": 0, "high": 20, "count": 2, "said": 10.0, "happened": 50.0}
    assert bands[1]["count"] == 3 and bands[1]["said"] == 90.0
    assert bands[1]["happened"] == pytest.approx(200 / 3)


def test_hand_worked_prediction_levels():
    def exact(item):
        view, faults, targets, _ = labs.prediction_position("X", item)
        p = fault_probabilities(view, faults)
        return [p[t] for t in targets]

    assert exact("1") == [F(1, 3)]
    assert exact("2") == [F(1, 3), F(1, 4)]
    # one fault in the middle leaves 1 for 7 free cells; two outside leave none
    assert exact("4")[0] == F(7, 8)
    assert exact("6") == [F(1, 8), F(2, 3)]


def test_intuition_is_wrong_on_at_least_two_levels():
    wrong = 0
    for item in labs.PREDICTION_LEVELS:
        view, faults, targets, _ = labs.prediction_position("X", item)
        p = fault_probabilities(view, faults)
        wrong += any(abs(labs.naive_guess(view, faults, t) - p[t]) >= F(1, 10) for t in targets)
    assert wrong >= 2


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize("item", ITEMS)
def test_prediction_truth_fits_the_readings(code, item):
    view, faults, targets, layout = labs.prediction_position(code, item)
    rows, cols = len(view), len(view[0])
    assert len(layout) == faults
    for r in range(rows):
        for c in range(cols):
            if view[r][c] is not None:
                assert sum(n in layout for n in neighbours(rows, cols, (r, c))) == view[r][c]
    assert all(view[r][c] is None for r, c in targets)


def test_prediction_outcomes_are_fair():
    """Across class codes, outcomes happen as often as the exact chances say."""
    expected = happened = 0.0
    for n in range(150):
        for item in ("4", "6", "7"):
            view, faults, targets, layout = labs.prediction_position(f"C{n}", item)
            p = fault_probabilities(view, faults)
            expected += float(p[targets[0]])
            happened += targets[0] in layout
    assert abs(expected - happened) < 4 * (450 * 0.25) ** 0.5


def test_prediction_class_outcomes_are_fair():
    expected = happened = count = 0
    for n in range(25):
        view, faults, targets, layout = labs.prediction_position(f"K{n}", "class")
        p = fault_probabilities(view, faults)
        expected += float(sum(p[t] for t in targets))
        happened += sum(t in layout for t in targets)
        count += len(targets)
    assert abs(expected - happened) < 4 * (count * 0.25) ** 0.5


# --- noisy sensor ---


def brute_noisy(rows, cols, faults, readings, noise, stuck):
    hidden = [(r, c) for r in range(rows) for c in range(cols) if (r, c) not in readings]
    total, hits = F(0), dict.fromkeys(hidden, F(0))
    for layout in combinations(hidden, faults):
        weight = F(1)
        for cell, values in readings.items():
            near = [x for x in neighbours(rows, cols, cell) if x in hits]
            if near:
                t = sum(x in layout for x in near)
                weight *= sensor_chance(values, t, len(near), noise, stuck)
        total += weight
        for cell in layout:
            hits[cell] += weight
    return {c: w / total for c, w in hits.items()}


def test_reading_chances_add_up_to_one():
    for n in range(1, 9):
        for t in range(n + 1):
            assert sum(reading_chance(v, t, n, F(1, 7)) for v in range(n + 1)) == 1
            both = sum(
                sensor_chance([a, b], t, n, F(1, 7), F(1, 5)) for a in range(n + 1) for b in range(n + 1)
            )
            assert both == 1


def test_noisy_matches_brute_force():
    rng = random.Random(4)
    for k in range(300):
        rows, cols = rng.randint(1, 3), rng.randint(3, 5)
        cells = [(r, c) for r in range(rows) for c in range(cols)]
        sensors = rng.sample(cells, rng.randint(1, min(5, len(cells) - 2)))
        faults = rng.randint(0, min(4, len(cells) - len(sensors)))
        noise, stuck = F(rng.randint(0, 4), 10), F(rng.randint(0, 4), 10)
        plant = Plant(rows, cols, faults, sensors, f"B{k}", noise, stuck)
        readings = plant.readings([rng.choice(sensors) for _ in range(3)])
        assert plant.probabilities(readings) == brute_noisy(rows, cols, faults, readings, noise, stuck)


def test_zero_noise_matches_the_perfect_engine():
    rng = random.Random(6)
    for _ in range(300):
        view, faults, _ = random_view(rng)
        readings = {
            (r, c): [v] for r, row in enumerate(view) for c, v in enumerate(row) if v is not None
        }
        assert noisy_probabilities(len(view), len(view[0]), faults, readings) == fault_probabilities(view, faults)


def test_predicted_and_simulated_fault_rates_agree():
    expected = happened = variance = 0.0
    for n in range(1500):
        plant = Plant(3, 4, 3, [(0, 1), (1, 2), (2, 0)], f"SIM{n}", "1/5", "1/5")
        p = plant.probabilities(plant.readings([(1, 2)]))
        cell = max(p, key=lambda c: (p[c], c))
        expected += float(p[cell])
        variance += float(p[cell] * (1 - p[cell]))
        happened += cell in plant.faults
    assert abs(expected - happened) < 4 * variance**0.5


def test_base_rate_level_is_fifty_fifty():
    plant, _, targets = noisy_plant("X", "2")
    assert plant.probabilities(plant.readings())[targets[0]] == F(1, 2)


def test_repeating_helps_with_noise_but_not_with_a_stuck_sensor():
    for code in CODES + [f"R{n}" for n in range(30)]:
        plant, budget, [target] = noisy_plant(code, "7")
        once = plant.probabilities(plant.readings())[target]
        again = plant.probabilities(plant.readings([(0, 0)] * budget))[target]
        assert once == again == F(17, 44)
    moved = 0
    for n in range(20):
        plant, budget, [target] = noisy_plant(f"R{n}", "3")
        moved += plant.probabilities(plant.readings()) != plant.probabilities(plant.readings([(0, 0)] * 2))
    assert moved >= 15  # readings 1, 1, 0 rightly cancel back to a single 1


@pytest.mark.parametrize("item", ITEMS)
def test_every_noisy_level_works_for_any_code(item):
    for code in CODES:
        plant, budget, targets = noisy_plant(code, item)
        assert set(targets) <= set(plant.hidden)
        shown = show("noisy", code, item)
        json.dumps(shown)
        assert "layout" not in json.dumps(shown)
    with pytest.raises(ValueError):
        check_repeats(plant, budget, [list(plant.sensors[0])] * (budget + 1))
    with pytest.raises(ValueError):
        check_repeats(plant, 4, [[0, 0] if (0, 0) not in plant.sensors else [9, 9]])


# --- results ---


def prediction_items(code="X"):
    return {i: {"answers": [50] * len(labs.prediction_position(code, i)[2])} for i in ITEMS}


def good_file(student="A. Student"):
    return build("prediction", "X", student, prediction_items())


def test_thirty_result_files_load():
    for n in range(30):
        lab = ("logic", "prediction", "noisy", "algorithms")[n % 4]
        items = {
            "logic": lambda: {"1": solved_logic("X", "1"), "class": solved_logic("X", "class")},
            "prediction": prediction_items,
            "noisy": lambda: {"1": {"answers": [50, 33]}, "3": {"repeats": [[0, 0]], "answers": [80]}},
            "algorithms": lambda: {"1": {"code": "x=1", "passed": True}, "class": {"code": "", "wins": 3, "games": 30}},
        }[lab]()
        text = json.dumps(build(lab, "X", f"Student {n}", json.loads(json.dumps(items))))
        out = check(text)
        assert out["problems"] == [] and out["student"] == f"Student {n}"
        assert out["unchecked"] == (lab == "algorithms")
        assert set(out["marks"]) == set(items)


def change(path, value, resign=False):
    data = copy.deepcopy(good_file())
    *keys, last = path
    here = data
    for k in keys:
        here = here[k]
    here[last] = value
    if resign:
        data["checksum"] = checksum(data)
    return json.dumps(data)


def test_edited_files_are_flagged():
    assert check(change(["student"], "Someone else"))["problems"] == ["edited"]
    assert "score" in check(change(["points", "1"], 100, True))["problems"]
    assert check(change(["items", "1"], {"answers": [500]}, True))["problems"][0] == "level-1"
    assert "level-2" in check(change(["items", "2"], "x", True))["problems"]
    assert "level-2" in check(change(["items", "2"], {"answers": [True, 5]}, True))["problems"]


@pytest.mark.parametrize(
    "text",
    ["", "{", "[]", "null", "5", '{"app":"FaultField"}', "[" * 100_000, " " * 500_000, '{"a":NaN}'],
    ids=range(9),
)
def test_broken_files_are_flagged(text):
    assert check(text)["problems"] == ["broken"]


@pytest.mark.parametrize("path, value", [
    (["lab"], "x"), (["lab"], []), (["items"], []), (["items"], {"9": {}}), (["classCode"], "a b"),
    (["student"], 5), (["student"], "x" * 61), (["points"], None), (["format"], 2),
])
def test_broken_fields_are_flagged(path, value):
    assert check(change(path, value, True))["problems"] == ["broken"]


@pytest.mark.parametrize("lab", ["logic", "prediction", "noisy", "algorithms"])
@pytest.mark.parametrize("attempt", [None, {}, {"save": 1}, {"save": {}}, {"answers": {}}, {"answers": [50, 50, 50, 50, 50, 50], "repeats": [[[]]]},
                                     {"code": 1}, {"answers": ["50"]}, {"repeats": 5, "answers": [1, -1]}, {"save": {"format": 1, "rows": []}}])
def test_broken_attempts_never_crash(lab, attempt):
    for item in ("1", "class"):
        with pytest.raises(ValueError):
            mark(lab, "X", item, attempt)


@pytest.mark.parametrize("value", ["=1+1", "+1", "-1", "@SUM(A1)", " =1", "\t=1", "\r=1", "\n=1"])
def test_csv_never_holds_a_formula(value):
    assert csv_cell(value).startswith('"\'')


def test_csv_quotes_and_rows():
    assert csv_cell('a"b,c') == '"a""b,c"'
    bad = {**check(json.dumps(good_file('=cmd|"x"!A1'))), "problems": ["edited"]}
    text = to_csv([bad, check("{")])
    assert text.count("\r\n") == 3 and "\"'=cmd" in text


def test_student_name_rules():
    for name in ("", "   ", "x" * 61):
        with pytest.raises(ValueError):
            good_file(name)


def test_huge_or_endless_saves_are_refused_quickly():
    import time

    good = solved_logic("X", "1")
    start = time.perf_counter()
    for change in ({"rows": 100, "cols": 100}, {"moves": [["flag", 0, 0]] * 5000}):
        with pytest.raises(ValueError):
            mark("logic", "X", "1", {"save": {**good["save"], **change}})
    assert time.perf_counter() - start < 1
