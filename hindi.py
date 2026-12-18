"""English -> Hindi helpers. Needs internet. Results are suggestions: always check them.

- names and places: written the way they sound (transliteration)
- phrases (workshop, designation, role, grade): translated
  ALL-CAPS abbreviations such as TGT or ICT stay as typed, unless listed in the glossary in config.json
"""
import json
import re
import urllib.parse
import urllib.request
from functools import lru_cache

from generator import CFG

GLOSSARY = {k.lower(): v for k, v in CFG.get("glossary", {}).items()}
ABBR = re.compile(r"\b[A-Z]{2,}\b")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


@lru_cache(maxsize=4096)
def _sound(word):
    q = urllib.parse.urlencode(
        {"text": word, "itc": "hi-t-i0-und", "num": 1, "cp": 0, "cs": 1, "ie": "utf-8", "oe": "utf-8", "app": "demopage"}
    )
    data = _get("https://inputtools.google.com/request?" + q)
    return data[1][0][1][0] if data[0] == "SUCCESS" else ""


@lru_cache(maxsize=4096)
def _translate(text):
    q = urllib.parse.urlencode({"client": "gtx", "sl": "en", "tl": "hi", "dt": "t", "q": text})
    data = _get("https://translate.googleapis.com/translate_a/single?" + q)
    return "".join(chunk[0] for chunk in data[0] if chunk[0]).strip()


def transliterate(text):
    return re.sub(r"[A-Za-z]+", lambda m: _sound(m.group().lower()) or m.group(), text)


def translate(text):
    hit = GLOSSARY.get(text.strip().lower())
    if hit:
        return hit

    def piece(s):                                   # keep surrounding brackets/spaces, translate the words
        pre, core, post = re.fullmatch(r"(\W*)(.*?)(\W*)", s, re.S).groups()
        return pre + (_translate(core) if core else "") + post

    out, pos = [], 0
    for m in ABBR.finditer(text):
        if m.start() > pos:
            out.append(piece(text[pos:m.start()]))
        out.append(GLOSSARY.get(m.group().lower(), m.group()))
        pos = m.end()
    if pos < len(text):
        out.append(piece(text[pos:]))
    return "".join(out)


def to_hindi(text, kind="text"):
    """kind: 'name' (sound-based) or 'text' (translation). Returns None if the service cannot be reached."""
    text = (text or "").strip()
    if not text:
        return ""
    try:
        return transliterate(text) if kind == "name" else translate(text)
    except Exception:
        return None


TEXT_WORDS = ("designation", "workshop", "course", "event", "role", "grade", "position", "subject",
              "topic", "department", "post", "rank", "remark")


def pairs(columns):
    """[(english_col, hindi_col, kind)] for every X_hi column that has an X_en column."""
    out = []
    for c in columns:
        if c.endswith("_hi") and c[:-3] + "_en" in columns:
            base = c[:-3]
            out.append((base + "_en", c, "text" if any(w in base for w in TEXT_WORDS) else "name"))
    return out
