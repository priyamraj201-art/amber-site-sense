"""Turn the words people use into records: cameras ("cctv 2", "the hoist cam"), roles ("the L3 supervisor"),
times ("2:30", "half past two") and items ("the valves"). Nothing here guesses: when two things fit about
equally well the caller gets both back and must ask.
"""
from __future__ import annotations

import difflib
import re
from datetime import datetime, timedelta
from typing import Any

from app import clock

CAM_WORDS = re.compile(r"\b(cctv|camera|cameras|cam|cams|feed|video|footage|view|the|please|me|show|open|live)\b")
NUM_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "first": "1", "second": "2",
             "third": "3", "fourth": "4"}


def _norm(s: str) -> str:
    s = (s or "").lower().replace("#", " ").replace("-", " ").replace("_", " ")
    s = re.sub(r"(cctv|cam|camera)(\d)", r"\1 \2", s)
    s = re.sub(r"\b(level|floor|l)\s*(\d)", r"l\2", s)
    for w, d in NUM_WORDS.items():
        s = re.sub(rf"\b{w}\b", d, s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def _core(s: str) -> str:
    """Normalised text without camera filler words ("show me cctv 2" -> "2", "hoist cam" -> "hoist")."""
    return " ".join(CAM_WORDS.sub(" ", _norm(s)).split())


# ------------------------------------------------------------------------------------------------ cameras
def camera_names(cam: dict[str, Any]) -> list[str]:
    from app import display as dsp

    out = [cam["id"], cam.get("name", ""), dsp.camera_place(cam["id"]), *(cam.get("aliases") or [])]
    if cam.get("gate_id"):
        out.append(cam["gate_id"])
    return [x for x in out if x]


def resolve_camera(text: str | None) -> dict[str, Any]:
    """{"camera": cfg | None, "score", "candidates": [cfg...], "all": bool}. A match must be clearly the best."""
    from app.settings import cameras_cfg

    cams = cameras_cfg()
    q = _norm(text or "")
    if not q:
        return {"camera": None, "score": 0.0, "candidates": [], "all": False}
    if re.fullmatch(r"(all|every|each|all the|all of the)( (camera|cameras|cams|cctv|feeds|tiles))?", q):
        return {"camera": None, "score": 1.0, "candidates": cams, "all": True}
    for c in cams:  # exact id
        if q == _norm(c["id"]):
            return {"camera": c, "score": 1.0, "candidates": [c], "all": False}
    qc = _core(text or "")
    qnums = set(re.findall(r"\d+", qc or q))
    scored: list[tuple[float, dict[str, Any]]] = []
    for c in cams:
        best = 0.0
        for name in camera_names(c):
            n, nc = _norm(name), _core(name)
            nnums = set(re.findall(r"\d+", nc or n))
            if qnums and nnums and not (qnums & nnums):
                continue  # "camera 2" never matches gate 1
            if q == n or (qc and qc == nc):
                best = 1.0
                break
            r = max(difflib.SequenceMatcher(None, q, n).ratio(),
                    difflib.SequenceMatcher(None, qc, nc).ratio() if qc and nc else 0.0)
            qt, nt = set((qc or q).split()), set((nc or n).split())
            if qt and nt:
                cover = len(qt & nt) / len(qt)
                if cover == 1.0:
                    r = max(r, 0.9 if len(nt) <= len(qt) + 1 else 0.82)
                elif cover >= 0.5:
                    r = max(r, 0.6 + 0.2 * cover)
            best = max(best, r)
        scored.append((round(best, 3), c))
    scored.sort(key=lambda x: -x[0])
    top = scored[0][0] if scored else 0.0
    close = [c for s, c in scored if s >= max(0.7, top - 0.05)]
    if top >= 0.8 and len(close) == 1:
        return {"camera": close[0], "score": top, "candidates": close, "all": False}
    return {"camera": None, "score": top, "candidates": close if top >= 0.6 else [], "all": False}


# ------------------------------------------------------------------------------------------------ roles
def resolve_role(text: str | None) -> str | None:
    """'the L3 supervisor' -> SUP-L3, 'gate supervisor' -> SUP-GATE, 'logistics lead' -> LEAD-LOG."""
    from app.settings import zones_cfg

    raw = (text or "").strip()
    ids = [s["id"] for s in zones_cfg().get("supervisors", [])]
    if raw.upper() in ids:
        return raw.upper()
    q = _norm(raw)
    m = re.search(r"\bl(\d)\b", q)
    if m and re.search(r"\b(sup|super|supervisor|supervisors|foreman|boss|lead)\b", q + " sup"):
        r = f"SUP-L{m.group(1)}"
        return r if r in ids else None
    if "gate" in q:
        return "SUP-GATE-B" if "backup" in q else "SUP-GATE"
    if re.search(r"\b(logistics|log lead|lead)\b", q):
        return "LEAD-LOG"
    if re.search(r"\b(pm|project manager|manager)\b", q):
        return "PM-01"
    if re.search(r"\b(receiver|receiving|rcv)\b", q):
        return "RCV-01"
    return None


# ------------------------------------------------------------------------------------------------ times
_HALF = re.compile(r"\b(half|quarter) (past|to) (\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b")
_WORD_H = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
           "ten": 10, "eleven": 11, "twelve": 12}


def parse_time(text: str | None, now: datetime | None = None) -> list[datetime]:
    """Candidate site times for '2:30', '2:30 pm', '14:30', 'half past two' (am and pm when not said)."""
    if not text:
        return []
    now = now or clock.now()
    t = text.lower()
    h = mi = None
    ampm = None
    m = _HALF.search(t)
    if m:
        hh = int(m.group(3)) if m.group(3).isdigit() else _WORD_H[m.group(3)]
        mins = 30 if m.group(1) == "half" else 15
        h, mi = (hh, mins) if m.group(2) == "past" else ((hh - 1) % 12 or 12, 60 - mins)
    else:
        m = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\b", t)
        if not m or (m.group(2) is None and m.group(3) is None and not re.search(r"\bat \d{1,2}\b", t)):
            return []
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        ampm = (m.group(3) or "").replace(".", "") or None
    if h is None or h > 23 or mi > 59:
        return []
    if ampm == "pm" and h < 12:
        h += 12
    elif ampm == "am" and h == 12:
        h = 0
    base = now.replace(second=0, microsecond=0)
    if ampm or h >= 13 or h == 0:
        return [base.replace(hour=h, minute=mi)]
    cands = [base.replace(hour=h % 12, minute=mi), base.replace(hour=h % 12 + 12, minute=mi)]
    return sorted(cands, key=lambda d: abs((d - now).total_seconds()))


# ------------------------------------------------------------------------------------------------ items
def item_groups(cartons: list[Any]) -> list[dict[str, Any]]:
    """Cartons grouped by part number -> [{label, part_number, codes, cartons}] (one choice per kind of item)."""
    from app import display as dsp

    groups: dict[str, dict[str, Any]] = {}
    for c in cartons:
        g = groups.setdefault(c.part_number, {"label": dsp.item_name(c.item_name, plural=True), "part_number": c.part_number,
                                              "codes": [], "cartons": []})
        g["codes"].append(c.label_code.split(":")[-1])
        g["cartons"].append(c)
    return list(groups.values())


def choice(label: str, say: str, **extra: Any) -> dict[str, Any]:
    """A button the UI shows: `label` in plain words, `say` is what is sent back to Amber when tapped."""
    return {"label": label, "say": say, **extra}


def recent(minutes: float) -> datetime:
    return clock.now() - timedelta(minutes=minutes)
