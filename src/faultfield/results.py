"""Result files: written by the student page, checked by the Teacher page.

The checksum catches casual edits and damaged files. It is not security: anyone who
reads this code can make a matching one. The re-marking is the stronger check.
"""

import hashlib
import json

from .labs import ITEMS, LABS, class_code, mark

FORMAT = 1
MAX_BYTES = 400_000


def checksum(data):
    body = {k: v for k, v in data.items() if k != "checksum"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(("faultfield-1:" + text).encode()).hexdigest()


def build(lab, code, student, items):
    if lab not in LABS:
        raise ValueError("no such lab")
    student = str(student).strip()
    if not 1 <= len(student) <= 60:
        raise ValueError("a name or ID has 1 to 60 characters")
    marks = {k: mark(lab, code, k, v) for k, v in items.items()}
    data = {
        "format": FORMAT,
        "app": "FaultField",
        "lab": lab,
        "classCode": class_code(code),
        "student": student,
        "items": items,
        "points": {k: m["points"] for k, m in marks.items()},
    }
    data["checksum"] = checksum(data)
    return data


def check(text):
    """Read one result file. Never raises; problems are listed instead.

    ``problems`` are codes: broken, edited, score, level-<n>. ``unchecked`` is True when
    the work is code, which is not re-run here.
    """
    out = {"problems": [], "unchecked": False, "student": "", "lab": "", "classCode": "", "marks": {}}
    try:
        if len(text) > MAX_BYTES:
            raise ValueError("file too large")
        data = json.loads(text, parse_constant=lambda name: float("nan"))
        if not isinstance(data, dict) or data.get("app") != "FaultField" or data.get("format") != FORMAT:
            raise ValueError("not a result file")
        student, lab, items, points = (data[k] for k in ("student", "lab", "items", "points"))
        if not isinstance(student, str) or not 1 <= len(student) <= 60 or lab not in LABS:
            raise ValueError("broken")
        if not isinstance(items, dict) or not isinstance(points, dict) or not set(items) <= set(ITEMS):
            raise ValueError("broken")
        code = class_code(data["classCode"])
        good = data.get("checksum") == checksum(data)
    except (ValueError, KeyError, TypeError, RecursionError):
        out["problems"].append("broken")
        return out
    out.update(student=student, lab=lab, classCode=code, unchecked=lab == "algorithms")
    if not good:
        out["problems"].append("edited")
    for item in ITEMS:
        if item not in items:
            continue
        try:
            out["marks"][item] = mark(lab, code, item, items[item])
        except (ValueError, RecursionError):
            out["problems"].append(f"level-{item}")
    if any(points.get(k) != m["points"] for k, m in out["marks"].items()) or set(points) != set(items):
        out["problems"].append("score")
    out["total"] = round(sum(m["points"] for m in out["marks"].values()) / len(ITEMS))
    return out


def csv_cell(value):
    """Text safe to open in a spreadsheet: quoted, and never read as a formula."""
    text = str(value)
    if text.lstrip()[:1] in ("=", "+", "-", "@") or text[:1] in ("\t", "\r", "\n"):
        text = "'" + text
    return '"' + text.replace('"', '""') + '"'


def to_csv(checked):
    head = ["Student", "Lab", "Class", "Total", *(f"Level {i}" if i != "class" else "Class puzzle" for i in ITEMS), "Problems", "Code not re-run"]
    rows = [head]
    for c in checked:
        marks = [c["marks"].get(i, {}).get("points", "") for i in ITEMS]
        rows.append([
            c["student"], c["lab"], c["classCode"], c.get("total", ""), *marks,
            " ".join(c["problems"]), "yes" if c["unchecked"] else "",
        ])
    return "\r\n".join(",".join(csv_cell(v) for v in row) for row in rows) + "\r\n"
