"""Use your own template.

- Image or PDF: the file is the background and you place text blocks on it.
- Word (.docx): type {name}, {date} ... in the document and they are replaced.
Any word in {curly brackets} becomes a column in the participants table.
"""
import io
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps

try:                                    # only needed for Word templates
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
except ImportError:
    Document = None

import generator as g

FIELD = g.FIELD_RE
DEVANAGARI = re.compile("[\u0900-\u097F]")
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


# ---------- fields ----------
def norm(text):
    """{Name} and {name} are the same field."""
    return FIELD.sub(lambda m: "{" + m.group(1).lower() + "}", text or "")


def fields_in(texts):
    seen = []
    for t in texts:
        for k in FIELD.findall(norm(str(t or ""))):
            if k not in seen:
                seen.append(k)
    return seen


def missing_fields(row, fields):
    return [f for f in fields if g.blank(row.get(f))]


def label(data):
    for k in ("name_en", "name", "full_name", "participant"):
        if data.get(k):
            return data[k]
    return next((v for v in data.values() if v), "certificate")


def rgb(value, default=(0, 0, 0)):
    h = str(value or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else default
    except ValueError:
        return default


# ---------- image / PDF templates ----------
def load_background(data, filename):
    """Image or first page of a PDF -> (jpeg_bytes, width_px, height_px)."""
    if filename.lower().endswith(".pdf"):
        img = pdfium.PdfDocument(data)[0].render(scale=200 / 72).to_pil()
    else:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if img.mode != "RGB":
        rgba = img.convert("RGBA")
        img = Image.new("RGB", rgba.size, "white")
        img.paste(rgba, mask=rgba.split()[3])
    img.thumbnail((2600, 2600))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue(), img.width, img.height


def page_mm(w_px, h_px):
    """Page the same shape as the template: 297 mm wide if landscape, 210 mm wide if portrait."""
    w = 297.0 if w_px >= h_px else 210.0
    return w, w * h_px / w_px


def draw_block(pdf, b, data, page_w, page_h):
    """Draw one text block (a dict). Returns its box (x, y, w, h) in mm."""
    text = norm(str(b.get("text") or "")).replace("\\n", "\n")
    num = lambda k, d=0.0: float(b.get(k) or d)
    x, y, w = num("x") * page_w / 100, num("y") * page_h / 100, num("w", 80) * page_w / 100
    size = num("size", 20)
    style = ("B" if b.get("bold") else "") + ("I" if b.get("italic") else "")
    color = rgb(b.get("color"))
    vcolor = rgb(b.get("var_color")) if str(b.get("var_color") or "").strip() else None
    align = b.get("align") or "left"

    full = FIELD.sub(lambda m: str(data.get(m.group(1), "")), text)
    hindi = bool(DEVANAGARI.search(full))
    sty = lambda fam: style if fam == "en" else style.replace("I", "")   # Hindi font has no italic

    def width(fam, t):
        pdf.set_font(fam, sty(fam), size)
        return pdf.get_string_width(t)

    space = width("hi" if hindi else "en", " ")
    lh = size * 0.3528 * 1.45
    cy = y
    for para in text.split("\n"):
        words = g._words(para, data, hindi)
        wid = [sum(width(f, t) for t, _, f in wd) for wd in words]
        lines, cur, cw = [], [], 0.0
        for i, ww in enumerate(wid):
            add = ww + (space if cur else 0)
            if cur and cw + add > w:
                lines.append(cur)
                cur, cw, add = [], 0.0, ww
            cur.append(i)
            cw += add
        lines.append(cur)
        for n, idx in enumerate(lines):
            total = sum(wid[i] for i in idx) + space * max(len(idx) - 1, 0)
            gap, xx = space, x
            if align == "center":
                xx = x + (w - total) / 2
            elif align == "right":
                xx = x + w - total
            elif align == "justify" and n < len(lines) - 1 and len(idx) > 1:
                gap = (w - sum(wid[i] for i in idx)) / (len(idx) - 1)
            for i in idx:
                for t, var, fam in words[i]:
                    pdf.set_font(fam, sty(fam), size)
                    pdf.set_text_color(*(vcolor if (var and vcolor) else color))
                    tw = pdf.get_string_width(t)
                    pdf.set_xy(xx, cy)
                    pdf.cell(tw + 0.2, lh, t)
                    xx += tw
                xx += gap
            cy += lh
    return x, y, w, cy - y


def render_image(spec, data):
    """spec: bg (jpeg bytes), page (w_mm, h_mm), blocks, covers. Returns (pdf_bytes, boxes_mm)."""
    W, H = spec["page"]
    pdf = g.make_pdf(W, H)
    pdf.image(io.BytesIO(spec["bg"]), 0, 0, W, H)
    for c in spec.get("covers", []):                       # paint over old text on the template
        f = lambda k, s: float(c.get(k) or 0) * s / 100
        pdf.set_fill_color(*rgb(c.get("color"), (255, 255, 255)))
        pdf.rect(f("x", W), f("y", H), f("w", W), f("h", H), style="F")
    shown = {k: f"‹{k}›" for k in fields_in(b.get("text") for b in spec["blocks"])}
    shown.update({k: v for k, v in data.items() if not g.blank(v)})
    boxes = [draw_block(pdf, b, shown, W, H) for b in spec["blocks"]]
    return bytes(pdf.output()), boxes


# ---------- Word templates ----------
def _roots(doc):
    roots = [doc.element.body]
    for s in doc.sections:
        for part in (s.header, s.footer, s.first_page_header, s.first_page_footer, s.even_page_header, s.even_page_footer):
            if not part.is_linked_to_previous:
                roots.append(part._element)
    return roots


def docx_fields(docx_bytes):
    doc = Document(io.BytesIO(docx_bytes))
    texts = ["".join(t.text or "" for t in p.iter(qn("w:t"))) for r in _roots(doc) for p in r.iter(qn("w:p"))]
    return fields_in(texts)


def _match_complex_script(t):
    """Hindi text uses the complex-script size and style in Word: copy them from the normal ones."""
    rpr = t.getparent().find(qn("w:rPr"))
    if rpr is None:
        return
    for src, dst in (("w:sz", "w:szCs"), ("w:b", "w:bCs"), ("w:i", "w:iCs")):
        s = rpr.find(qn(src))
        if s is not None and rpr.find(qn(dst)) is None:
            e = OxmlElement(dst)
            if s.get(qn("w:val")) is not None:
                e.set(qn("w:val"), s.get(qn("w:val")))
            s.addnext(e)


def _fill_paragraph(p, data):
    """Replace {fields} even when Word has split them across several runs. Run formatting is kept."""
    ts = list(p.iter(qn("w:t")))
    full = "".join(t.text or "" for t in ts)
    if "{" not in full:
        return
    spans, pos = [], 0
    for t in ts:
        n = len(t.text or "")
        spans.append((pos, pos + n))
        pos += n
    for m in reversed(list(FIELD.finditer(full))):          # last match first, so earlier offsets stay valid
        key = m.group(1).lower()
        if key not in data:
            continue
        s, e = m.span()
        i = next(i for i, (a, b) in enumerate(spans) if a <= s < b)
        j = next(i for i, (a, b) in enumerate(spans) if a < e <= b)
        ti, tj = ts[i], ts[j]
        head, tail = ti.text[: s - spans[i][0]], tj.text[e - spans[j][0]:]
        if i == j:
            ti.text = head + data[key] + tail
        else:
            ti.text = head + data[key]
            for k in range(i + 1, j):
                ts[k].text = ""
            tj.text = tail
        ti.set(XML_SPACE, "preserve")
        tj.set(XML_SPACE, "preserve")
        if DEVANAGARI.search(data[key]):
            _match_complex_script(ti)


def docx_fill(docx_bytes, data):
    doc = Document(io.BytesIO(docx_bytes))
    d = {k.lower(): str(v) for k, v in data.items()}
    for root in _roots(doc):
        for p in root.iter(qn("w:p")):
            _fill_paragraph(p, d)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def soffice():
    for name in ("soffice", "libreoffice"):
        if shutil.which(name):
            return shutil.which(name)
    for p in (r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if Path(p).exists():
            return p
    return None


def docx_to_pdf(files):
    """{name: docx_bytes} -> {name: pdf_bytes}. Empty if LibreOffice is missing. One start for all files."""
    exe = soffice()
    if not exe or not files:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        for name, b in files.items():
            (d / f"{name}.docx").write_bytes(b)
        try:
            subprocess.run([exe, "--headless", f"-env:UserInstallation={(d / 'lo').as_uri()}", "--convert-to", "pdf",
                            "--outdir", str(d), *[str(d / f"{n}.docx") for n in files]],
                           capture_output=True, timeout=900)
        except Exception:
            return {}
        return {n: (d / f"{n}.pdf").read_bytes() for n in files if (d / f"{n}.pdf").exists()}


# ---------- ZIP ----------
def build_zip(rows, fields, make, progress=None):
    """make(row) -> pdf bytes. Returns (zip_bytes, problems)."""
    buf, problems = io.BytesIO(), []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, row in enumerate(rows, 1):
            miss = missing_fields(row, fields)
            if miss:
                problems.append((i, "missing: " + ", ".join(miss)))
            else:
                z.writestr(f"{i:03d}_{g.safe_name(label(row))}.pdf", make(row))
            if progress:
                progress(i / len(rows))
    return buf.getvalue(), problems


def build_docx_zip(rows, fields, docx_bytes, progress=None):
    """Word template -> PDFs if LibreOffice is available, otherwise Word files. Returns (zip, problems, got_pdf)."""
    problems, files = [], {}
    for i, row in enumerate(rows, 1):
        miss = missing_fields(row, fields)
        if miss:
            problems.append((i, "missing: " + ", ".join(miss)))
        else:
            files[f"{i:03d}_{g.safe_name(label(row))}"] = docx_fill(docx_bytes, row)
        if progress:
            progress(0.5 * i / len(rows))
    pdfs = docx_to_pdf(files)
    if progress:
        progress(1.0)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, b in files.items():
            z.writestr(f"{name}.pdf", pdfs[name]) if name in pdfs else z.writestr(f"{name}.docx", b)
    return buf.getvalue(), problems, bool(pdfs)
