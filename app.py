import io
import json

import pandas as pd
import pypdfium2 as pdfium
import streamlit as st
from PIL import ImageDraw

import generator as g
import hindi
import templates as t

st.set_page_config(page_title="Certificate Generator", page_icon="📜")
st.title("Certificate Generator")
S = st.session_state
D = g.CFG["defaults"]
T, N = st.column_config.TextColumn, st.column_config.NumberColumn

BLOCK_COLS = ["text", "x", "y", "w", "size", "align", "bold", "italic", "color", "var_color"]
COVER_COLS = ["x", "y", "w", "h", "color"]
DEFAULT_BLOCKS = [dict(text="{name}", x=10.0, y=45.0, w=80.0, size=36.0, align="center", bold=True, italic=False,
                       color="#000000", var_color="")]
LABELS = {"title_en": "Title", "name_en": "Name (English)", "name_hi": "Name (Hindi)",
          "designation_en": "Designation (English)", "designation_hi": "Designation (Hindi)",
          "school_en": "School (English)", "school_hi": "School (Hindi)"}


def to_img(pdf_bytes, scale=1.6):
    return pdfium.PdfDocument(pdf_bytes)[0].render(scale=scale).to_pil()


def blocks_df(records, cols, numbers, flags):
    df = pd.DataFrame(records).reindex(columns=cols)
    for c in numbers:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    for c in flags:
        df[c] = df[c].fillna(False).astype(bool)
    for c in cols:
        if c not in numbers and c not in flags:
            df[c] = df[c].fillna("").astype(object)
    return df


@st.cache_data(show_spinner=False)
def background(data, name):
    return t.load_background(data, name)


# =====================================================================
# 1. TEMPLATE
# =====================================================================
mode = st.radio("Certificate template", ["Built-in KVS certificate", "My own template (image, PDF or Word)"],
                horizontal=True)

if mode.startswith("Built-in"):
    EVENT_KEYS = ["workshop_en", "workshop_hi", "date", "days", "hours", "year",
                  "region_en", "region_hi", "role_en", "role_hi", "grade_en", "grade_hi",
                  "principal_en", "principal_hi"]
    for k in EVENT_KEYS:
        S.setdefault(k, D[k])

    def autofill(src, dst, kind):
        """Runs when an English box changes: fill the matching Hindi box."""
        out = hindi.to_hindi(S[src], kind)
        S["offline"] = out is None
        if out is not None:
            S[dst] = out

    st.subheader("Workshop details")
    st.caption("Type in English and press Enter. The Hindi box fills in by itself. You can correct it.")
    st.text_input("Workshop name (English)", key="workshop_en",
                  on_change=autofill, args=("workshop_en", "workshop_hi", "text"))
    st.text_input("Workshop name (Hindi)", key="workshop_hi")
    c1, c2, c3, c4 = st.columns(4)
    c1.text_input("Date", key="date", help="Format: dd-mm-yyyy")
    c2.text_input("Days", key="days")
    c3.text_input("Duration (hours)", key="hours")
    c4.text_input("Year", key="year")
    with st.expander("More details (region, role, grade)"):
        for en, hi, label, kind in [("region_en", "region_hi", "Regional office", "name"),
                                    ("role_en", "role_hi", "Role", "text"),
                                    ("grade_en", "grade_hi", "Grade", "text")]:
            a, b = st.columns(2)
            a.text_input(f"{label} (English)", key=en, on_change=autofill, args=(en, hi, kind))
            b.text_input(f"{label} (Hindi)", key=hi)

    st.subheader("Principal")
    p1, p2 = st.columns(2)
    p1.text_input("Principal name (English)", key="principal_en",
                  on_change=autofill, args=("principal_en", "principal_hi", "name"))
    p2.text_input("Principal name (Hindi)", key="principal_hi")
    sig_file = st.file_uploader("Principal's signature (PNG or JPG)", type=["png", "jpg", "jpeg"], key="sig_up",
                                help="A photo of a signature on white paper is fine. A PNG with a transparent background is best.")
    clean = st.checkbox("Remove the paper background from the signature", value=True)
    saved_sig = g.saved_signature()
    if sig_file:
        signature = g.prepare_signature(sig_file.getvalue(), clean)
    else:
        signature = saved_sig
    if signature:
        st.image(signature, width=220, caption="Signature on the certificate" + ("" if sig_file else " (saved)"))
    else:
        st.caption("No signature added. The signature space stays blank.")

    event = {k: S[k].strip() for k in EVENT_KEYS}
    if st.button("Save these as default"):
        g.save_event(event)
        if sig_file:
            g.save_signature(signature)
        st.success("Saved. They will be filled in next time." + (" The signature is saved too." if sig_file else ""))
    if saved_sig and st.button("Remove the saved signature"):
        g.delete_signature()
        st.rerun()

    columns = g.TABLE_COLUMNS
    prep = lambda row: g.prepare(row, event)
    preview = lambda data: to_img(g.render(data, signature))
    build = lambda rows, progress: (*g.build_zip(rows, progress, event, signature), "")
    sig = str(sorted(event.items())) + str(hash(signature))
    sample_file = g.sample_xlsx()

else:
    f = st.file_uploader("Upload your certificate template", type=["png", "jpg", "jpeg", "webp", "pdf", "docx"])
    if not f:
        st.info("Word: type the changing words in curly brackets, like {name} and {date}.\n\n"
                "Image or PDF: you will place the text on it in the next step.")
        st.stop()
    raw, ext, tid = f.getvalue(), f.name.lower().rsplit(".", 1)[-1], (f.name, f.size)

    if ext == "docx":
        if t.Document is None:
            st.error("Word templates need one extra package. Close the app, run:  python -m pip install python-docx  "
                     "and start the app again. Images and PDFs work without it.")
            st.stop()
        fields = t.docx_fields(raw)
        if not fields:
            st.warning("No fields found. In Word, type the words that change inside curly brackets, "
                       "for example {name}, {course}, {date}. Then upload the file again.")
            st.stop()
        st.success("Fields found in your Word file: " + ", ".join("{" + x + "}" for x in fields))
        if not t.soffice():
            st.info("PDF output needs LibreOffice, which was not found. You will get Word files instead.")

        def preview(row):
            pdf = t.docx_to_pdf({"p": t.docx_fill(raw, row)}).get("p")
            return to_img(pdf) if pdf else None

        def build(rows, progress):
            z, p, pdf_ok = t.build_docx_zip(rows, fields, raw, progress)
            return z, p, "" if pdf_ok else "LibreOffice was not found, so the ZIP has Word files."

        columns, sig = list(fields), f.name + str(f.size)

    else:
        bg, w_px, h_px = background(raw, f.name)
        if S.get("tid") != tid:
            S.tid, S.bver = tid, S.get("bver", 0) + 1
            S.blocks0 = blocks_df(DEFAULT_BLOCKS, BLOCK_COLS, ["x", "y", "w", "size"], ["bold", "italic"])
            S.covers0 = blocks_df([], COVER_COLS, ["x", "y", "w", "h"], [])

        with st.expander("Save or load the text layout"):
            st.caption("Save the layout once, then load it next time with the same template.")
            saved = st.file_uploader("Saved layout (.json)", type="json", key="layout_up")
            if saved and S.get("layout_id") != (saved.name, saved.size):
                try:
                    j = json.loads(saved.getvalue())
                    S.blocks0 = blocks_df(j["blocks"], BLOCK_COLS, ["x", "y", "w", "size"], ["bold", "italic"])
                    S.covers0 = blocks_df(j.get("covers", []), COVER_COLS, ["x", "y", "w", "h"], [])
                    S.layout_id, S.bver = (saved.name, saved.size), S.bver + 1
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not read that layout file: {e}")

        st.subheader("Text on the certificate")
        st.caption("Each row is one piece of text. Use {name}, {course}, {date} and so on for the words that change. "
                   "X, Y and Width are percent of the page. Use \\n for a new line.")
        blocks = st.data_editor(
            S.blocks0, num_rows="dynamic", key=f"blocks_{S.bver}",
            column_config={
                "text": T("Text", width="large"),
                "x": N("X %", min_value=0, max_value=100, step=0.5), "y": N("Y %", min_value=0, max_value=100, step=0.5),
                "w": N("Width %", min_value=1, max_value=100, step=0.5), "size": N("Size (pt)", min_value=4, max_value=200, step=1),
                "align": st.column_config.SelectboxColumn("Align", options=["left", "center", "right", "justify"]),
                "bold": st.column_config.CheckboxColumn("Bold"), "italic": st.column_config.CheckboxColumn("Italic"),
                "color": T("Color", help="For example #000000"),
                "var_color": T("Changing words color", help="Optional. Colors only the {fields}, for example #1F3C88"),
            })
        with st.expander("Cover old text on the template (optional)"):
            st.caption("Paints a box over text that is already printed on your template. Use the same color as the background.")
            covers = st.data_editor(
                S.covers0, num_rows="dynamic", key=f"covers_{S.bver}",
                column_config={c: N(c.upper() + " %", min_value=0, max_value=100, step=0.5) for c in "xywh"} | {"color": T("Color")})

        brec = [b for b in blocks.fillna("").to_dict("records") if str(b["text"]).strip()]
        crec = [c for c in covers.fillna("").to_dict("records") if c["w"] and c["h"]]
        st.download_button("Save this layout", json.dumps({"blocks": brec, "covers": crec}, ensure_ascii=False),
                           "certificate_layout.json", "application/json")
        spec = dict(bg=bg, page=t.page_mm(w_px, h_px), blocks=brec, covers=crec)
        fields = t.fields_in(b["text"] for b in brec)

        if "table" in S:
            first = g.rows_from_df(S.table)[:1]
        else:
            first = []
        pdf, boxes = t.render_image(spec, first[0] if first else {})
        img = to_img(pdf, 1.4)
        if st.checkbox("Show the text boxes on the preview", value=True):
            d, k = ImageDraw.Draw(img), img.width / spec["page"][0]
            for n, (x, y, w, h) in enumerate(boxes, 1):
                d.rectangle((x * k, y * k, (x + w) * k, (y + h) * k), outline="red", width=1)
                d.text((x * k + 3, y * k + 2), str(n), fill="red")
        st.image(img)
        if not fields:
            st.warning("Add at least one changing field, for example {name}, to a text row.")
            st.stop()

        columns = list(fields)
        for c in fields:        # a Hindi field gets an English column too, so Hindi can be filled automatically
            if c.endswith("_hi") and c[:-3] + "_en" not in columns:
                columns.insert(columns.index(c), c[:-3] + "_en")
        preview = lambda data: to_img(t.render_image(spec, data)[0])
        build = lambda rows, progress: (*t.build_zip(rows, fields, lambda r: t.render_image(spec, r)[0], progress), "")
        sig = json.dumps([tid, brec, crec], ensure_ascii=False)

    prep = lambda row: (row, t.missing_fields(row, fields))
    buf = io.BytesIO()
    pd.DataFrame(columns=columns).to_excel(buf, index=False)
    sample_file = buf.getvalue()

if S.get("offline"):
    st.warning("Could not reach the translation service (it needs internet). Type the Hindi text yourself.")

# =====================================================================
# 2. PARTICIPANTS
# =====================================================================
st.subheader("Participants")
st.write("Upload an Excel file, or type the people straight into the table. You can edit the table after uploading too.")
with st.expander("Excel columns"):
    st.write("Column names must match the fields of the template (capital letters and spaces do not matter): "
             + ", ".join(columns))
    st.download_button("Download an Excel file with these columns", sample_file, "participants.xlsx")
upload = st.file_uploader("Participant Excel file (.xlsx)", type="xlsx")

if "table" not in S:
    S.table, S.ver = g.to_table([{}]), 0
if upload and S.get("loaded") != (upload.name, upload.size):
    try:
        loaded = g.load_rows(upload)
    except Exception as e:
        st.error(f"Could not read the Excel file: {e}")
        loaded = None
    if loaded and not set(loaded[0]) & set(columns):
        st.error("None of the Excel columns match the template fields.\n\nExcel has: " + ", ".join(loaded[0])
                 + "\n\nTemplate needs: " + ", ".join(columns))
    elif loaded:
        S.table, S.loaded = g.to_table(loaded, columns), (upload.name, upload.size)
        S.ver += 1
        st.rerun()
    elif loaded is not None:
        st.error("The Excel file has no data rows.")

# keep the table columns in step with the template (no data is dropped)
extra = [c for c in S.table.columns if c not in columns and any(not g.blank(v) for v in S.table[c])]
if list(S.table.columns) != columns + extra:
    S.table = g.tidy(S.table.reindex(columns=columns + extra))
    S.ver += 1

cfg = {c: T(LABELS.get(c, c)) for c in S.table.columns}
if "title_en" in cfg:
    cfg["title_en"] = st.column_config.SelectboxColumn("Title", options=g.TITLES)
edited = st.data_editor(S.table, num_rows="dynamic", key=f"editor_{S.ver}", column_config=cfg)

with st.expander("Fill one column for everyone"):
    c1, c2 = st.columns(2)
    col, val = c1.selectbox("Column", list(edited.columns)), c2.text_input("Value")
    if st.button("Fill all rows"):
        df = edited.astype(object).reset_index(drop=True)
        used = df.apply(lambda r: any(not g.blank(v) for v in r), axis=1)
        df.loc[used, col] = val
        S.table = g.tidy(df)
        S.ver += 1
        st.rerun()

if hindi.pairs(list(edited.columns)):
    if st.button("Auto-fill Hindi"):
        df, offline = edited.astype(object).reset_index(drop=True), False
        with st.spinner("Translating..."):
            for en, hi, kind in hindi.pairs(list(df.columns)):
                for i in df.index:
                    if g.blank(df.at[i, hi]) and not g.blank(df.at[i, en]):
                        out = hindi.to_hindi(str(df.at[i, en]), kind)
                        if out is None:
                            offline = True
                            break
                        df.at[i, hi] = out
                if offline:
                    break
        S.table, S.offline = g.tidy(df), offline
        S.ver += 1
        st.rerun()
    st.caption("Auto-filled Hindi is a suggestion. Names are written by sound, so please check the spelling in the table.")

# =====================================================================
# 3. PREVIEW AND DOWNLOAD
# =====================================================================
rows = g.rows_from_df(edited)
if not rows:
    st.info("Add at least one person to the table.")
    st.stop()

pick = st.selectbox("Preview", range(len(rows)), format_func=lambda i: f"{i + 1}. {t.label(rows[i])}")
data, missing = prep(rows[pick])
if missing:
    st.warning("This row cannot be generated yet. Missing: " + ", ".join(missing))
    if any(m.endswith("_hi") for m in missing):
        st.info("Click Auto-fill Hindi, or type the Hindi text in the table.")
else:
    img = preview(data)
    if img is None:
        st.info("The preview needs LibreOffice, which was not found. The ZIP will still be made.")
    else:
        st.image(img)

key = hash(str(rows) + sig)
if st.button("Generate all certificates", type="primary"):
    bar = st.progress(0.0)
    zip_bytes, problems, note = build(rows, bar.progress)
    S["result"] = (key, zip_bytes, problems, len(rows), note)

result = S.get("result")
if result and result[0] == key:
    _, zip_bytes, problems, total, note = result
    done = total - len(problems)
    st.success(f"{done} of {total} certificates ready")
    if note:
        st.info(note)
    for n, why in problems:
        st.warning(f"Row {n} skipped ({why})")
    if done:
        st.download_button("Download ZIP", zip_bytes, "certificates.zip", "application/zip")
