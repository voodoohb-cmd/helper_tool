# Helper Tool

A collection of small productivity utilities.

---

## 📄 pdf_combiner — PDF Combiner

Merges multiple PDF files into a single PDF, driven by a simple Markdown configuration file.  
Ships as both a Python script and a standalone Windows executable (`cb_pdf.exe`) — no Python install required for the `.exe`.

### Features

- **Config-driven** — list input files and an output name in a plain Markdown file; no command-line juggling
- **Auto-dependency install** — detects the active environment (venv, conda, pipenv, poetry, system) and installs `pypdf` automatically if it's missing
- **Supports both** `pypdf` (modern) and `PyPDF2` (legacy) — uses whichever is available
- **Frozen `.exe`** — self-contained Windows executable with all dependencies bundled; no Python required
- **Clear feedback** — per-file page counts, total pages, and output file size printed on completion

### Quick Start

#### Option A — Standalone Executable (Windows, no Python needed)

1. Copy `pdf_combiner/dist/cb_pdf.exe` to the folder containing your PDFs.
2. Edit (or create) `pdf_config.md` in that same folder:

   ```markdown
   # PDF Combiner Configuration

   ## Output File
   combined.pdf

   ## Input Files (in order)
   1. cover_letter.pdf
   2. resume.pdf
   3. transcript.pdf
   ```

3. Double-click `cb_pdf.exe` **or** run it from a terminal:

   ```
   cb_pdf.exe
   ```

#### Option B — Python Script

**Requirements:** Python 3.7+

```bash
# Generate a sample config, then edit it
python pdf_combiner/cb_pdf.py --init

# Run with the default config file (pdf_config.md)
python pdf_combiner/cb_pdf.py

# Run with a custom config file
python pdf_combiner/cb_pdf.py --config path/to/my_config.md
```

> `pypdf` is installed automatically on first run if it isn't already present.

### Config File Format (`pdf_config.md`)

```markdown
# PDF Combiner Configuration
<!-- Edit this file, then run:  python cb_pdf.py -->

## Output File
combined_output.pdf

## Input Files (in order)
1. chapter1.pdf
2. chapter2.pdf
3. chapter3.pdf
```

| Section | Description |
|---------|-------------|
| `## Output File` | Name (or path) of the merged PDF to write |
| `## Input Files (in order)` | Numbered list of PDFs to merge, top to bottom |

- Paths are relative to the **working directory** when the tool is run.
- Absolute paths are also accepted.
- Lines that don't match `*.pdf` are silently ignored, so comments are safe.

### CLI Reference

| Flag | Default | Description |
|------|---------|-------------|
| *(none)* | — | Merge PDFs using `pdf_config.md` |
| `--init` | — | Create a sample `pdf_config.md` and exit |
| `--config FILE` | `pdf_config.md` | Use a custom config file |

### Building the Executable

```bash
pip install pyinstaller pypdf
pyinstaller --onefile pdf_combiner/cb_pdf.py
# Output: dist/cb_pdf.exe
```

### Project Structure

```
helper_tool/
├── pdf_combiner/
│   ├── cb_pdf.py          # Python script (source)
│   ├── cb_pdf.spec        # PyInstaller build spec
│   ├── pdf_config.md      # Example / working config
│   └── dist/
│       └── cb_pdf.exe     # Pre-built Windows executable
└── README.md
```
