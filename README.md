# Certificate Generator

Run locally:
    pip install -r requirements.txt
    streamlit run app.py

Deploy free: push this folder to GitHub, then create an app on Streamlit Community Cloud (main file: app.py).

Templates (choose at the top of the app)
    Built-in KVS certificate   the original design, with the workshop details form.
    My own template:
        Image (.png .jpg .webp) or PDF   the file is the background. You add text rows and set their position.
            Use {name}, {course}, {date}... for the words that change. Save the layout to reuse it later.
            If the template already has old text printed on it, hide it with "Cover old text".
        Word (.docx)   type {name}, {course}, {date}... in the document. The design stays exactly as you made it.
            Output is PDF if LibreOffice is installed on the computer, otherwise Word files.
            (On Streamlit Cloud, add a packages.txt file containing: libreoffice-writer. Not tested.)

Participants
    Upload Excel, or type into the table. Column names must match the template fields.
    Any word in {curly brackets} is a column. Capital letters and spaces in Excel headers do not matter.

Hindi
    If a field ends with _hi (for example name_hi) and the table has the matching _en column (name_en),
    "Auto-fill Hindi" fills the empty cells. It needs internet (hindi.py). Names are written by sound, so check them.
    Capital abbreviations such as TGT or ICT stay as typed. To translate one, add it to "glossary" in config.json.

Files
    app.py         the web app
    generator.py   built-in certificate and PDF helpers
    templates.py   your own templates (image, PDF, Word)
    hindi.py       English to Hindi helper
    template.png   background of the built-in certificate
    config.json    built-in certificate wording, positions, defaults, glossary
    fonts/         Noto Sans and Noto Sans Devanagari (open license)
