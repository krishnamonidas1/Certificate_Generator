"""Certificate generator core: Excel rows -> PDF certificates -> ZIP.

Uses fpdf2 + uharfbuzz so Hindi (Devanagari) text is shaped correctly,
with no system libraries needed.
"""
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from fpdf import FPDF
from PIL import Image, ImageFilter, ImageOps

BASE = Path(__file__).parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
EVENT_FILE = BASE / "event.json"                   # workshop details saved from the app
if EVENT_FILE.exists():
    CFG["defaults"].update(json.loads(EVENT_FILE.read_text(encoding="utf-8")))
FONTS = BASE / "fonts"
TEMPLATE = BASE / CFG["template"]
TEMPLATE_W, TEMPLATE_H = Image.open(TEMPLATE).size   # template size in px
SIGNATURE_FILE = BASE / "signature.png"            # signature saved from the app
W_MM, H_MM = CFG["page_mm"]
K = W_MM / TEMPLATE_W                              # mm per template pixel
PT = K * 72 / 25.4                                 # points per template pixel
COL = CFG["colors"]
LAY = CFG["layout"]
FIELD_RE = re.compile(r"\{(\w+)\}")
# every {field} used in the paragraph wording, plus year/date
NEEDED = sorted(set(FIELD_RE.findall(CFG["paragraphs"]["hindi"] + CFG["paragraphs"]["english"])) | {"year", "date"})

TITLE_HI = {"mr": "श्री", "mrs": "श्रीमती", "ms": "सुश्री", "miss": "सुश्री", "dr": "डॉ."}
TITLES = ["Mr", "Mrs", "Ms", "Miss", "Dr"]
ENGLISH_COLUMNS = ["title_en", "name_en", "designation_en", "school_en"]          # required in Excel
TABLE_COLUMNS = ["title_en", "name_en", "name_hi", "designation_en", "designation_hi", "school_en", "school_hi"]


# ---------- data ----------
def _clean(v):
    v = str(v).strip()
    if v.lower() in ("nan", "none", "nat"):
        return ""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})( 00:00:00)?", v)      # Excel date -> dd-mm-yyyy
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else v


def blank(v):
    return _clean(v) == ""


def rows_from_df(df):
    rows = [{k: _clean(v) for k, v in r.items()} for r in df.to_dict("records")]
    return [r for r in rows if any(r.values())]


def load_rows(file):
    df = pd.read_excel(file, dtype=str)
    df.columns = [re.sub(r"\s+", "_", str(c).strip().lower()) for c in df.columns]
    return rows_from_df(df)


def to_table(rows, columns=None):
    """Rows -> DataFrame for the editable table (given columns first, extra Excel columns after)."""
    columns = columns or TABLE_COLUMNS
    df = pd.DataFrame(rows, dtype=object).fillna("")
    for c in columns:
        if c not in df:
            df[c] = ""
    return tidy(df[columns + [c for c in df.columns if c not in columns]])


def _title(v):
    t = str(v).strip().strip(".").capitalize()
    return t if t in TITLES else None


def tidy(df):
    """Plain text cells; Title cells must be one of TITLES (or empty)."""
    df = df.fillna("").astype(object)
    if "title_en" in df:
        df["title_en"] = df["title_en"].map(_title)
    return df


def prepare(row, event=None):
    """Merge defaults, workshop details and one participant row (later wins). Returns (data, missing_fields)."""
    d = dict(CFG["defaults"])
    d.update(event or {})
    d.update({k: v for k, v in row.items() if v})
    if not d.get("title_hi"):
        d["title_hi"] = TITLE_HI.get(d.get("title_en", "").lower().strip("."), "")
    d["day_word"] = "day" if d.get("days") == "1" else "days"
    return d, [k for k in NEEDED if not d.get(k)]


def safe_name(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_") or "certificate"


# ---------- drawing ----------
def make_pdf(w_mm, h_mm):
    """Empty page of any size with all fonts loaded and Hindi shaping on."""
    pdf = FPDF("L" if w_mm > h_mm else "P", "mm", (min(w_mm, h_mm), max(w_mm, h_mm)))
    pdf.set_auto_page_break(False)
    pdf.set_margin(0)
    for style, f in (("", "NotoSans-Regular"), ("B", "NotoSans-Bold"), ("I", "NotoSans-Italic"), ("BI", "NotoSans-BoldItalic")):
        pdf.add_font("en", style, str(FONTS / f"{f}.ttf"))
    for style, f in (("", "NotoSansDevanagari-Regular"), ("B", "NotoSansDevanagari-Bold")):
        pdf.add_font("hi", style, str(FONTS / f"{f}.ttf"))
    pdf.set_text_shaping(True)
    pdf.add_page()
    return pdf


def _new_pdf():
    pdf = make_pdf(W_MM, H_MM)
    pdf.image(str(TEMPLATE), 0, 0, W_MM, H_MM)
    return pdf


def _width(pdf, fam, style, size, text):
    pdf.set_font(fam, style, size)
    return pdf.get_string_width(text)


def _put(pdf, text, x_px, center_px, fam, style, size_px, color):
    size = size_px * PT
    lh = size * 0.3528 * 1.6
    pdf.set_font(fam, style, size)
    pdf.set_text_color(*color)
    pdf.set_xy(x_px * K, center_px * K - lh / 2)
    pdf.cell(pdf.get_string_width(text) + 0.5, lh, text)


def _words(template, data, hindi):
    """Split the paragraph into words; each word is a list of (text, is_variable, font)."""
    runs = []
    for part in re.split(r"(\{\w+\})", template):
        if part:
            m = FIELD_RE.fullmatch(part)
            runs.append((data[m.group(1)], True) if m else (part, False))
    words, cur = [], []
    for text, var in runs:
        for piece in re.split(r"(\s+)", text):
            if not piece:
                continue
            if piece.isspace():
                if cur:
                    words.append(cur)
                    cur = []
                continue
            if hindi:   # Devanagari font has no Latin letters, so switch font for A-Z words
                for sub in filter(None, re.split(r"([A-Za-z]+)", piece)):
                    cur.append((sub, var, "en" if sub[0].isascii() and sub[0].isalpha() else "hi"))
            else:
                cur.append((piece, var, "en"))
    if cur:
        words.append(cur)
    return words


def paragraph(pdf, template, data, lay, hindi):
    style, size = lay["style"], lay["size_px"] * PT
    words = _words(template, data, hindi)
    wid = [sum(_width(pdf, f, style, size, t) for t, _, f in w) for w in words]
    space = _width(pdf, "hi" if hindi else "en", style, size, " ")
    left, right = lay["left"] * K, lay["right"] * K
    # greedy wrap
    lines, cur, cur_w = [], [], 0.0
    for i, w in enumerate(wid):
        avail = (right - left) - (lay["indent"] * K if not lines else 0)
        add = w + (space if cur else 0)
        if cur and cur_w + add > avail:
            lines.append(cur)
            cur, cur_w, add = [], 0.0, w
        cur.append(i)
        cur_w += add
    lines.append(cur)
    lh = size * 0.3528 * 1.6
    for n, idx in enumerate(lines):
        x = left + (lay["indent"] * K if n == 0 else 0)
        avail = (right - left) - (lay["indent"] * K if n == 0 else 0)
        gap = space
        if n < len(lines) - 1 and len(idx) > 1:                 # justify all but the last line
            gap = (avail - sum(wid[i] for i in idx)) / (len(idx) - 1)
        y = (lay["first_center"] + n * lay["pitch"]) * K - lh / 2
        for i in idx:
            for text, var, fam in words[i]:
                pdf.set_font(fam, style, size)
                pdf.set_text_color(*(COL["variable"] if var else COL["text"]))
                w = pdf.get_string_width(text)
                pdf.set_xy(x, y)
                pdf.cell(w + 0.2, lh, text)
                x += w
            x += gap
    return [" ".join("".join(t for t, _, _ in words[i]) for i in idx) for idx in lines]


def prepare_signature(raw, clean=True):
    """Signature photo or PNG -> transparent PNG bytes, cropped to the ink.
    clean=True turns the light paper of a photo into transparency."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGBA")
    img.thumbnail((1200, 1200))
    alpha = np.asarray(img.getchannel("A"), dtype=float)
    if clean and alpha.min() >= 250:                           # opaque photo: paper -> transparent, ink stays
        gray = img.convert("L")
        paper = np.asarray(gray.filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.GaussianBlur(12)), dtype=float)
        rel = np.asarray(gray, dtype=float) / np.maximum(paper, 1)      # 1.0 = paper, lower = ink (even if lighting is uneven)
        alpha = np.clip((0.90 - rel) * 255 / 0.45, 0, 255)
        img.putalpha(Image.fromarray(alpha.astype("uint8")))
    if (alpha < 250).any():
        box = Image.fromarray(((alpha > 20) * 255).astype("uint8")).getbbox()
        if box:
            img = img.crop((max(box[0] - 4, 0), max(box[1] - 4, 0), min(box[2] + 4, img.width), min(box[3] + 4, img.height)))
    img.thumbnail((1200, 600))
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def saved_signature():
    return SIGNATURE_FILE.read_bytes() if SIGNATURE_FILE.exists() else None


def save_signature(png):
    SIGNATURE_FILE.write_bytes(png)


def delete_signature():
    SIGNATURE_FILE.unlink(missing_ok=True)


def _principal(pdf, data, signature):
    """Signature image above the 'Principal' label, and the principal's name under it."""
    if signature:
        x0, y0, x1, y1 = LAY["signature"]["box"]
        kx, ky = K, H_MM / TEMPLATE_H                          # the template image fills the page exactly
        im = Image.open(io.BytesIO(signature))
        s = min((x1 - x0) * kx / im.width, (y1 - y0) * ky / im.height)
        w, h = im.width * s, im.height * s
        pdf.image(io.BytesIO(signature), (x0 + x1) / 2 * kx - w / 2, y1 * ky - h, w, h)
    hi, en = data.get("principal_hi", ""), data.get("principal_en", "")
    text = f"({hi}) / ({en})" if hi and en else f"({hi or en})" if (hi or en) else ""
    if text:
        p = LAY["principal"]
        words = _words(text.replace("{", "").replace("}", ""), {}, True)
        size = p["size_px"] * PT
        space = _width(pdf, "hi", "", size, " ")
        wid = [sum(_width(pdf, f, "", size, t) for t, _, f in w) for w in words]
        x = p["center_x"] * K - (sum(wid) + space * (len(words) - 1)) / 2
        lh = size * 0.3528 * 1.6
        for w, ww in zip(words, wid):
            for t, _, fam in w:
                pdf.set_font(fam, "", size)
                pdf.set_text_color(*COL["text"])
                tw = pdf.get_string_width(t)
                pdf.set_xy(x, p["center_y"] * K - lh / 2)
                pdf.cell(tw + 0.2, lh, t)
                x += tw
            x += space


def render(data, signature=None):
    """One participant (prepared dict) -> PDF bytes. signature: PNG bytes or None (blank)."""
    pdf = _new_pdf()
    paragraph(pdf, CFG["paragraphs"]["hindi"], data, LAY["hindi"], True)
    paragraph(pdf, CFG["paragraphs"]["english"], data, LAY["english"], False)
    y, d = LAY["year"], LAY["date"]
    _put(pdf, data["year"], y["x"], y["center_y"], "en", "B", y["size_px"], COL["green"])
    _put(pdf, data["date"], d["x"], d["center_y"], "en", "B", d["size_px"], COL["text"])
    _principal(pdf, data, signature)
    return bytes(pdf.output())


def build_zip(rows, progress=None, event=None, signature=None):
    """All rows -> (zip_bytes, list of (row_number, problem))."""
    buf, problems = io.BytesIO(), []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, row in enumerate(rows, 1):
            data, missing = prepare(row, event)
            if missing:
                problems.append((i, "missing: " + ", ".join(missing)))
            else:
                z.writestr(f"{i:03d}_{safe_name(data['name_en'])}.pdf", render(data, signature))
            if progress:
                progress(i / len(rows))
    return buf.getvalue(), problems


def save_event(event):
    """Keep the workshop details as the new defaults (written to event.json)."""
    CFG["defaults"].update(event)
    EVENT_FILE.write_text(json.dumps(event, ensure_ascii=False, indent=2), encoding="utf-8")


def sample_xlsx():
    rows = [
        ("Mr", "Sunil Bagdi", "सुनील बागड़ी", "TGT (WE)", "TGT (कार्य शिक्षा)", "DIPHU", "दिफु"),
        ("Mrs", "Anita Das", "अनीता दास", "PRT", "PRT", "DIPHU", "दिफु"),
        ("Ms", "Pooja Sharma", "पूजा शर्मा", "PGT (Maths)", "PGT (गणित)", "DIPHU", "दिफु"),
    ]
    buf = io.BytesIO()
    pd.DataFrame(rows, columns=["title_en", "name_en", "name_hi", "designation_en", "designation_hi", "school_en", "school_hi"]).to_excel(buf, index=False)
    return buf.getvalue()
