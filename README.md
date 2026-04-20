# NotebookLLM Automation — Bulk Document Uploader

Automates uploading team documents (PDFs, text files, URLs) to your NotebookLM notebooks using browser automation (Playwright). No NotebookLM API is required.

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.10 or higher |
| pip | Latest |
| Access to | [notebooklm.google.com](https://notebooklm.google.com) via your Salesforce Google account |

---

## Project Structure

```
notebookllm-automation/
├── config/
│   └── notebooks.json          # Your notebook URLs and document mappings (you fill this in)
├── notebooklm_uploader/
│   ├── auth.py                 # Google login and session management
│   ├── config.py               # Config loader and validator
│   ├── uploader.py             # Playwright upload logic
│   └── main.py                 # CLI entry point
├── requirements_uploader.txt   # Python dependencies
└── README.md                   # This file
```

---

## Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd notebookllm-automation
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate        # Mac / Linux
# venv\Scripts\activate         # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements_uploader.txt
playwright install chromium
```

---

## Configuration

Before running the uploader, you need to fill in `config/notebooks.json` with:
- The URL of each NotebookLM notebook
- The documents (files or URLs) to upload into each notebook

### Step 1 — Set `base_docs_dir`

This is the folder on your machine where all your team documents are stored.

```json
{
  "base_docs_dir": "/Users/your-name/Documents/team-docs",
  ...
}
```

All file paths listed under `sources` are **relative to this folder**.

---

### Step 2 — Get each notebook's URL

1. Go to [notebooklm.google.com](https://notebooklm.google.com)
2. Open a notebook (e.g. "Daily Ops")
3. Copy the URL from your browser address bar — it looks like:
   ```
   https://notebooklm.google.com/notebook/abc123-def456-...
   ```
4. Paste it into the `"url"` field for that notebook in `config/notebooks.json`

> Repeat for each notebook. Notebooks that still have `REPLACE_WITH_NOTEBOOK_ID` in the URL are automatically skipped.

---

### Step 3 — Add your documents

For each notebook, list its sources. Two types are supported:

| Type | Description | Example |
|---|---|---|
| `file` | Local file on your machine (PDF, TXT, MD, DOCX) | `"sprint_notes.pdf"` |
| `url` | A public or internal website URL (Confluence, Wiki, etc.) | `"https://confluence.../page"` |

**Example `notebooks.json`:**

```json
{
  "base_docs_dir": "/Users/your-name/Documents/team-docs",
  "notebooks": [
    {
      "name": "Daily Ops (Scrum notes, Sprint)",
      "url": "https://notebooklm.google.com/notebook/PASTE-REAL-ID-HERE",
      "sources": [
        { "type": "file", "path": "daily_ops/sprint_notes_q1.pdf" },
        { "type": "file", "path": "daily_ops/retro_jan2026.pdf" },
        { "type": "url",  "url": "https://confluence.your-company.com/scrum-notes" }
      ]
    },
    {
      "name": "KnowledgeTransfer",
      "url": "https://notebooklm.google.com/notebook/PASTE-REAL-ID-HERE",
      "sources": [
        { "type": "file", "path": "kt/onboarding_guide.pdf" },
        { "type": "file", "path": "kt/setup_guide.pdf" }
      ]
    },
    {
      "name": "Reliability (Runbooks)",
      "url": "https://notebooklm.google.com/notebook/PASTE-REAL-ID-HERE",
      "sources": [
        { "type": "file", "path": "runbooks/incident_p1_response.pdf" }
      ]
    }
  ]
}
```

> Notebooks with no documents ready yet can have `"sources": []` — they will be skipped cleanly.

---

## Running the Uploader

### Step 1 — Dry run (validate config, no uploads)

Always run this first to catch any config errors before doing real uploads.

```bash
python -m notebooklm_uploader.main --dry-run
```

**Expected output:**

```
=== DRY RUN — nothing will be uploaded ===

  Notebook : Daily Ops (Scrum notes, Sprint)
  URL      : https://notebooklm.google.com/notebook/abc123
    [FILE] /Users/your-name/Documents/team-docs/daily_ops/sprint_notes_q1.pdf
    [URL]  https://confluence.your-company.com/scrum-notes

  Notebook : KnowledgeTransfer
  URL      : https://notebooklm.google.com/notebook/def456
    [FILE] /Users/your-name/Documents/team-docs/kt/onboarding_guide.pdf
```

Fix any errors reported before proceeding.

---

### Step 2 — One-time Google login

This opens a real browser window so you can log in with your Salesforce Google account. You only need to do this once (until the session expires).

```bash
python -m notebooklm_uploader.main --login
```

**What to do:**
1. A Chrome browser window opens and navigates to NotebookLM
2. Complete the Google login with your Salesforce account
3. Wait until you can see your notebooks on the screen
4. Switch back to the terminal and press **Enter**
5. The session is saved locally — the browser closes automatically

> The session file (`.auth_state.json`) is stored with owner-only permissions and is excluded from git.

---

### Step 3 — Test with a single notebook first

Before running the full upload, test with one notebook to confirm everything works.

```bash
python -m notebooklm_uploader.main --only "Daily Ops (Scrum notes, Sprint)"
```

Then open that notebook in NotebookLM and verify the sources appeared.

---

### Step 4 — Run the full bulk upload

Once the single notebook test passes, upload all notebooks:

```bash
python -m notebooklm_uploader.main
```

**Expected output:**

```
11:45:01  INFO      Starting upload for 5 notebook(s).
11:45:03  INFO      Opening notebook: https://notebooklm.google.com/notebook/abc123
11:45:07  INFO        [FILE] Uploading 'sprint_notes_q1.pdf' ...
11:45:14  INFO        [OK]   'sprint_notes_q1.pdf' uploaded.
11:45:16  INFO        [URL]  Adding source URL: https://confluence.../scrum-notes
11:45:19  INFO        [OK]   URL source added.
11:45:20  INFO      [Daily Ops] Done — 2 uploaded, 0 failed out of 2 sources.
...

============================================================
UPLOAD SUMMARY
============================================================
  [OK     ] Daily Ops (Scrum notes, Sprint)  —  2 uploaded, 0 failed
  [OK     ] KnowledgeTransfer  —  2 uploaded, 0 failed
  [OK     ] Reliability (Runbooks)  —  1 uploaded, 0 failed
------------------------------------------------------------
  Total uploaded: 5   Total failed: 0
============================================================
```

---

## All Available Commands

| Command | What it does |
|---|---|
| `python -m notebooklm_uploader.main` | Upload all configured notebooks |
| `python -m notebooklm_uploader.main --login` | One-time Google login / refresh expired session |
| `python -m notebooklm_uploader.main --dry-run` | Validate config and print plan, no uploads |
| `python -m notebooklm_uploader.main --only "Name"` | Upload specific notebook(s) by name |
| `python -m notebooklm_uploader.main --config /path/to/file.json` | Use a custom config file |

**Multiple notebooks with `--only`:**

```bash
python -m notebooklm_uploader.main --only "Daily Ops (Scrum notes, Sprint)" "KnowledgeTransfer" "Reliability (Runbooks)"
```

---

## Uploading New Documents Later

When new documents are added (new sprint notes, updated runbooks, etc.):

1. Add the new file path or URL to the relevant notebook entry in `config/notebooks.json`
2. Run the uploader — existing sources are automatically skipped, only new ones are added:

```bash
python -m notebooklm_uploader.main --only "Daily Ops (Scrum notes, Sprint)"
```

---

## Session Expiry

If the session expires (usually after a few days), re-run the login step:

```bash
python -m notebooklm_uploader.main --login
```

Then run the upload as normal.

---

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Auth state not found` | Login has not been run | Run `--login` first |
| `Session has expired` | Google session timed out | Re-run `--login` |
| `Notebook did not load` | Wrong notebook URL in config | Copy the URL fresh from your browser |
| `File not found` | Wrong path in config | Check `base_docs_dir` + relative path matches actual file location |
| `Path traversal detected` | File path contains `..` | Use a direct relative path without `..` |
| `Unsupported file type` | File is not PDF/PPTX/DOCX/TXT/MD | See Supported Document Types section — convert to PDF |
| `Timeout uploading` | Large file or slow connection | The upload will be marked as failed in the summary — retry with `--only` for that notebook |
| Notebook skipped | URL still has `REPLACE_WITH_NOTEBOOK_ID` | Paste the real notebook URL into `notebooks.json` |

---

## Supported Document Types

### Supported (upload directly)

| Format | Extension | Notes |
|---|---|---|
| PDF | `.pdf` | Recommended format — best compatibility |
| PowerPoint | `.pptx` | Slides are supported directly |
| Word document | `.docx` | Supported directly |
| Plain text | `.txt` | Supported directly |
| Markdown | `.md` | Supported directly |
| Website / Confluence page | `https://` URL | Any publicly accessible or internal URL |

### Not Supported (convert before uploading)

| Format | Extension | What to do instead |
|---|---|---|
| Excel spreadsheet | `.xlsx`, `.xls` | Export as PDF: `File → Save As → PDF` |
| Old PowerPoint | `.ppt` | Re-save as `.pptx` or export as PDF |
| Old Word | `.doc` | Re-save as `.docx` or export as PDF |
| Google Slides | `.gslides` | Export as PDF or `.pptx`: `File → Download` |
| Google Docs | `.gdoc` | Export as PDF or `.docx`: `File → Download` |
| Google Sheets | `.gsheet` | Export as PDF: `File → Download → PDF` |
| Images | `.jpg`, `.png`, `.gif` | Not supported — extract text content into a `.txt` file |
| CSV / spreadsheet data | `.csv` | Convert to PDF or paste key data into a `.txt` file |
| Code files | `.py`, `.js`, `.java` etc. | Paste into a `.txt` file |
| ZIP / archives | `.zip`, `.tar` | Extract and upload individual supported files |
| Video files | `.mp4`, `.mov` | Use a YouTube URL instead if video is on YouTube |

> **Quick rule:** When in doubt, export as PDF. NotebookLM handles PDF best across all content types.

---

## Security Notes

- The `.auth_state.json` session file is stored with owner-only read/write permissions (`600`) and is excluded from git
- `config/notebooks.json` is excluded from git — do not commit it as it may contain internal URLs
- No credentials or tokens are stored in the code
