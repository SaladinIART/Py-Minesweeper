import json
import re
from fractions import Fraction
from pathlib import Path

import pytest

from faultfield.labs import ITEMS, NOISY_LEVELS, PREDICTION_LEVELS, read_picture
from faultfield.museum import EXHIBITS
from faultfield.noisy import noisy_probabilities
from faultfield.probability import fault_probabilities

WEB = Path(__file__).parents[1] / "web"
TEXT = json.loads((WEB / "text" / "en.json").read_text(encoding="utf-8"))
JS = {p.name: p.read_text(encoding="utf-8") for p in WEB.glob("*.js") if p.name != "sw.js"}
LABS = ("logic", "prediction", "noisy", "algorithms")


def find(key):
    here = TEXT
    for part in key.split("."):
        here = here[part]
    return here


def test_every_fixed_key_exists():
    keys = {k for js in JS.values() for k in re.findall(r"""(?:\bt|paragraphs)\(["']([\w.-]+)["']""", js)}
    assert len(keys) > 60
    for key in keys:
        find(key)


def test_every_built_key_exists():
    for lab in LABS:
        for part in ("title", "why", "guided", "predict", "reflect", "plan"):
            assert find(f"{lab}.{part}")
        assert set(find(f"{lab}.levels")) == set(ITEMS)
        find(f"nav.{lab}")
    assert set(find("museum.exhibits")) == set(EXHIBITS)
    for e in find("museum.exhibits").values():
        assert set(e) == {"title", "symptom", "task", "hint", "lesson", "tests"}
    for rule in ("single", "pair", "total", "cases"):
        find(f"hint.{rule}")
    for s in ("ready", "playing", "won", "lost"):
        find(f"play.status.{s}")


def test_no_visible_words_are_typed_into_the_code():
    """Anything a student reads must come from the language file, so BM can be added."""
    for name, js in JS.items():
        js = re.sub(r"(?m)^\s*//.*$|/\*.*?\*/", "", js, flags=re.S)
        for text in re.findall(r"""textContent = ["'`]([^"'`]+)["'`]""", js):
            assert not re.search(r"[A-Za-z]{2}", re.sub(r"\$\{[^}]*\}", "", text)) or "FaultField" in text, (name, text)
        for text in re.findall(r"""\},\s*"([^"]*[a-z]{3}[^"]*)"\)""", js):
            pytest.fail(f"{name}: {text}")


@pytest.mark.parametrize("lab", LABS)
def test_worked_examples_are_true(lab):
    checked = 0
    for ex in [*find(f"{lab}.guided"), find(f"{lab}.predict")]:
        check = ex.get("check")
        if check:
            p = fault_probabilities(read_picture(ex["view"]), check["faults"])
            for r, c, want in check["cells"]:
                assert p[r, c] == Fraction(want), ex
                checked += 1
    assert checked or lab in ("noisy", "algorithms")


def test_noisy_worked_examples_are_true():
    def p(values, noise="0", stuck="0", cols=11):
        return noisy_probabilities(1, cols, 1, {(0, 0): values}, Fraction(noise), Fraction(stuck))[0, 1]

    assert p([1], "1/10") == Fraction(1, 2)
    assert p([1, 1], "1/10") == Fraction(9, 10)
    assert p([1], stuck="3/10") == p([1, 1], stuck="3/10") == Fraction(17, 44)
    assert p([1], "1/20", cols=21) == Fraction(1, 2)  # the pump question
    assert NOISY_LEVELS["2"][2] == "1/10" and NOISY_LEVELS["7"][3] == "3/10"


def test_levels_and_text_agree():
    assert PREDICTION_LEVELS["4"][0] == PREDICTION_LEVELS["5"][0] == find("prediction.guided")[1]["view"]


def test_glossary():
    terms = find("glossary.terms")
    assert 38 <= len(terms) <= 45 and all(len(t) == 3 and all(t) for t in terms)
    assert len({t[0] for t in terms}) == len(terms)


def test_stage_times_fit_two_halves():
    minutes = [int(row[0].split()[0]) for row in find("teach.stages")]
    assert sum(minutes[:4]) == 60 and sum(minutes) == 120


def test_teaching_pack_is_current():
    """web/teach must match the engine. If this fails, run tools/build_teaching.py."""
    import importlib.util

    root = WEB.parent
    spec = importlib.util.spec_from_file_location("build_teaching", root / "tools" / "build_teaching.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    files = tool.build()
    assert len(files) == 12
    for name, text in files.items():
        assert (WEB / "teach" / name).read_text(encoding="utf-8") == text
        assert (WEB / "teach" / name).name in {p.name for p in (WEB / "teach").glob("*.html")}
