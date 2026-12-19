# Certificate Generator

Make hundreds of certificates in a few minutes. You give it a certificate design and an Excel list of names. It gives you one PDF per person, all packed in a single ZIP file.

It works with English and Hindi text. You can use the built-in KVS workshop certificate, with the principal's name and signature added by you, or upload your own design as an image, a PDF or a Word file.

Your files stay on your computer. The only thing that goes online is the optional "Auto-fill Hindi" button (see the Hindi section).


## 1. What you need

- Python 3.10 or newer. To check, open a terminal and type: python --version
  If Python is missing, download it from python.org. On Windows, tick "Add Python to PATH" during setup.
- A web browser.
- Internet only for the Auto-fill Hindi button, and for the first install.
- LibreOffice (free, libreoffice.org) only if you use a Word template and want PDF output.


## 2. Install (one time)

1. Unzip the certificate_tool folder.
2. Open a terminal inside that folder.
   Windows: open the folder, click the address bar, type cmd and press Enter.
   Mac or Linux: open Terminal and use cd to go to the folder.
3. Install the packages:

       python -m pip install -r requirements.txt

   If you see a message like "No module named ...", the install did not finish. Run this command again.


## 3. Start the app

In the same terminal run:

    python -m streamlit run app.py

Your browser opens the app at http://localhost:8501. If it does not open, copy that address into the browser.
To stop the app, go back to the terminal and press Ctrl+C.


## 4. Quick start: the built-in KVS certificate

1. At the top, keep "Built-in KVS certificate" selected.
2. Fill the Workshop details: workshop name, date, days, duration in hours, and year. Then set the principal's name and upload the signature (see section 5).
   Type the English workshop name and press Enter. The Hindi box fills in by itself. Check it and correct it if needed.
3. Add your participants. Either upload an Excel file (see section 6), or type them straight into the table.
4. Click Auto-fill Hindi to fill any empty Hindi cells. Then read the Hindi names and fix any spelling.
5. Pick a person in Preview and look at the certificate.
6. Click Generate all certificates, then Download ZIP.

The ZIP contains files like 001_Krishna_Moni_Das.pdf, 002_Neha_Borah.pdf and so on.

To keep your workshop details for next time, click "Save these as default".


## 5. Principal's name and signature

The built-in certificate has a blank space for the signature. The principal's name is printed under the "Principal" label.

1. Under "Principal", type the name in English and press Enter. The Hindi name fills in by itself. Check the spelling.
2. Upload the signature as a PNG or JPG.
3. Keep "Remove the paper background from the signature" ticked if it is a photo on paper. Untick it if you want the picture exactly as it is.
4. Look at the preview. The signature appears above the "Principal" label.
5. Click "Save these as default" to keep the name and the signature for next time. The signature is stored in a file called signature.png next to app.py. Click "Remove the saved signature" to delete it.

If you do not add a signature, the space stays blank. You can then sign the printed certificates by hand.

For a good signature picture:
- Sign with dark ink on plain white paper.
- Take the photo in good light, straight from above, with the signature filling most of the picture.
- A PNG with a transparent background is the best.
- The signature is shrunk to fit a box above the label. A wide and short signature looks best.

Do not upload signature.png to a public GitHub repository.


## 6. The Excel file for the built-in certificate

Use the first sheet. Row 1 holds the column names. Capital letters and spaces in the names do not matter.
A ready example is included: sample_participants.xlsx.

| Column | Required | Example |
|---|---|---|
| title_en | yes | Mr, Mrs, Ms, Miss or Dr |
| name_en | yes | Krishna Moni Das |
| designation_en | yes | TGT (WE) |
| school_en | yes | DIPHU |
| name_hi | no, can be auto-filled | सुनील बागड़ी |
| designation_hi | no, can be auto-filled | TGT (कार्य शिक्षा) |
| school_hi | no, can be auto-filled | दिफु |

The Hindi title (श्री, श्रीमती, सुश्री, डॉ.) is added by itself from title_en.

The workshop details usually come from the form, so they are the same for everyone. To give one person something different, add a column for it. A value in the Excel file beats the form for that person. You can use these columns:

date, days, hours, year, workshop_en, workshop_hi, region_en, region_hi, role_en, role_hi, grade_en, grade_hi, principal_en, principal_hi

The signature is the same for all certificates in one run. It cannot be different for each person.

Tips:
- Write dates as dd-mm-yyyy, for example 31-10-2026. Excel date cells are also fine.
- Leave a cell empty if you want to use the form value or the Auto-fill.
- Empty rows are ignored.


## 7. Using the table in the app

After you upload Excel, the people appear in a table. You can still change anything.

- Click a cell to edit it.
- To add a person, use the empty row at the bottom of the table.
- To delete a person, tick the box at the left of the row and press the Delete key or the bin icon.
- "Fill one column for everyone" sets one value in a whole column, for example the same school for all rows.

The table is what gets printed. Whatever you see there goes on the certificates.


## 8. Using your own template

At the top choose "My own template (image, PDF or Word)", then upload your file.
The Excel column names must match the changing words (fields) in your template. A field is any word in curly brackets, like {name}, {course} or {date}. Use only letters, numbers and underscores. {Name} and {name} are the same.

The app shows the exact column names you need under "Excel columns". You can download an empty Excel file with those columns from there.

### 7a. Image or PDF template

Good files: PNG, JPG, WEBP, or a PDF (only the first page is used). A big, sharp image gives sharper printing. Leave the area for the changing text empty.

1. Upload the file.
2. Under "Text on the certificate", each row is one piece of text. The first row is already set up as {name}. Change it and add more rows.

| Column | What it does |
|---|---|
| Text | The words to print. Put changing words in curly brackets, for example: has completed {course} on {date}. Use \n for a new line. |
| X % | How far from the left edge the text box starts. 0 is the left edge, 100 is the right edge. |
| Y % | How far from the top edge. 0 is the top, 100 is the bottom. |
| Width % | How wide the text box is. Long text wraps inside this width. |
| Size (pt) | Font size. 12 is normal reading size. Titles are usually 30 to 50. |
| Align | left, center, right or justify. |
| Bold, Italic | Tick for bold or italic. |
| Color | A color code like #000000 for black. |
| Changing words color | Optional. Prints only the {fields} in another color, for example #1F3C88 for dark blue. |

3. Look at the preview. Keep "Show the text boxes on the preview" ticked while you place things. Red boxes with numbers show where each row prints. Change X, Y, Width and Size until it looks right.
4. If your template already has old text printed on it, open "Cover old text on the template". Each row paints a box over the old text. Set X, Y, Width and Height in percent, and set Color to match the background, for example #FFFFFF for white.
5. Click "Save this layout" once you are happy. It downloads certificate_layout.json.
   Next time, upload the same template, open "Save or load the text layout", and load that file. You do not need to place everything again.

Example: a name in the middle of the page.

    Text: {name}    X: 10   Y: 45   Width: 80   Size: 36   Align: center   Bold: ticked

Hindi and English can be mixed in one row. The right font is chosen for each word.

### 7b. Word template

1. In Word, design your certificate the way you like. Type the changing words in curly brackets, for example {name}, {course}, {date}.
2. Save it as .docx and upload it. The app lists the fields it found.
3. The look, fonts and layout stay exactly as in your Word file. The placeholder takes the formatting of the text where you typed it.

Good to know:
- Fields work in the main page, in tables, and in headers and footers. They should also work in text boxes, but this is not tested.
- For Hindi names, use a font in Word that supports Hindi, for example Nirmala UI.
- PDF output needs LibreOffice installed on the computer. Without it you get Word (.docx) files in the ZIP and the preview is not shown. If you see "No module named docx", run: python -m pip install python-docx


## 9. Hindi auto-fill

Where it works:
- In the workshop details of the built-in certificate: type English, press Enter, and the Hindi box fills.
- In the table: click Auto-fill Hindi. It fills only empty cells. It needs a pair of columns that end in _en and _hi, for example name_en and name_hi.
  In your own template, if you use {name_hi}, the app adds a name_en column so you can type English and fill Hindi.

How it works:
- Names, schools and places are written by sound. Krishna Moni Das becomes कृष्णा मोनी दास.
- Other text, like a designation or a workshop name, is translated.
- Capital abbreviations such as TGT, ICT or PGT stay as typed. A few are expanded by a small glossary in config.json, for example WE becomes कार्य शिक्षा. You can add more entries to the "glossary" section.

Please read these before you print:
- The result is a suggestion. Always check the Hindi spelling of names in the table.
- It needs internet. If it cannot connect, the app shows a warning and you type the Hindi yourself.
- The text you auto-fill is sent to Google's online translation services. Do not use it for anything private.


## 10. Generate and download

1. Choose a person in Preview and check how the certificate looks.
2. Click Generate all certificates.
3. Click Download ZIP.

If a person has a missing field, that row is skipped and the app tells you which field is missing and which row number. Fix it in the table and click Generate again. The other certificates are still made.

Files are named with the row number and the English name, for example 003_Pooja_Sharma.pdf.


## 11. Fixing common problems

| Problem | What to do |
|---|---|
| No module named ... | Run: python -m pip install -r requirements.txt |
| streamlit is not recognized | Use: python -m streamlit run app.py |
| The page does not open | Open http://localhost:8501 by hand. Check that the terminal is still running. |
| "None of the Excel columns match the template fields" | The Excel column names are different from the template fields. Rename them in Excel, or use the table. |
| "Missing: name_hi" | The Hindi cell is empty. Click Auto-fill Hindi or type it. |
| Auto-fill Hindi shows a warning | No internet, or the service is blocked. Type the Hindi yourself. |
| The signature looks faint, or has a grey box around it | Use a clearer photo on plain white paper, in good light. Keep "Remove the paper background" ticked. A transparent PNG works best. |
| The signature is too small | Crop the picture closer to the signature, so it fills most of the picture. |
| Hindi spelling is not right | Edit the cell in the table. The table is what gets printed. |
| Text is too long or runs off the certificate | In your own template, raise Width % or lower Size (pt). |
| Preview or PDF is missing for a Word template | Install LibreOffice, then start the app again. |
| Old text still shows through on an image template | Add a row in "Cover old text" and match the background color. |
| The ZIP is large | Each PDF holds the template image. Use a smaller template image. |
| A saved default did not come back | Defaults are saved in event.json next to app.py. Online hosts may clear this file. |


## 12. Put it online (optional, free)

1. Create a GitHub account and upload the certificate_tool folder to a new repository.
2. Go to share.streamlit.io, sign in, and create a new app from that repository. Set the main file to app.py.
3. Share the link you get.

Notes:
- Auto-fill Hindi works online because the server has internet.
- Saved defaults may reset when the app restarts.
- PDF from Word templates needs LibreOffice on the server. Add a file named packages.txt next to app.py with one line: libreoffice-writer. This is not tested.
- Anyone with the link can use the app, so do not put private data in it unless you protect it.


## 13. Change the built-in certificate (advanced)

Everything for the built-in certificate is in config.json.
- "defaults": the starting workshop details.
- "paragraphs": the wording of the Hindi and English paragraphs. Anything in {curly brackets} is replaced and printed in blue.
- "layout": positions and sizes of the text, in pixels of template.png. "signature" is the box where the signature picture goes. "principal" is where the principal's name line is printed.
- "glossary": words that are replaced by a fixed Hindi text during Auto-fill.

In template.png the signature and the principal's name are already erased, and the "Principal" label stays. To use a different background for the built-in certificate, replace template.png with your image. Erase the old changing text from it first, then adjust "layout" in config.json to match.

If you only want a different design, it is easier to use "My own template" in the app.


## 14. What is in the folder

| File | What it is |
|---|---|
| app.py | The web app. This is the file you start. |
| generator.py | The built-in certificate and the PDF code. |
| templates.py | Your own templates: image, PDF and Word. |
| hindi.py | The English to Hindi helper. |
| config.json | Wording, positions, defaults and glossary of the built-in certificate. |
| template.png | The background of the built-in certificate. |
| sample_participants.xlsx | An example Excel file. |
| fonts/ | Noto Sans and Noto Sans Devanagari fonts (open license). They are needed for Hindi text. |
| requirements.txt | The packages to install. |
| event.json | Created when you click "Save these as default". |
| signature.png | Created when you save a signature. Not included at the start. |


## 15. Credits

Fonts: Noto Sans and Noto Sans Devanagari by Google, under the SIL Open Font License.