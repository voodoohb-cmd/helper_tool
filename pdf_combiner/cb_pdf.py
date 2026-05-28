#!/usr/bin/env python3
"""
cb_pdf.py — PDF Combiner Tool
==============================
Combines multiple PDF files into one based on a Markdown configuration file.

Usage:
    python cb_pdf.py              # Run with default config (pdf_config.md)
    python cb_pdf.py --init       # Create a sample config file and exit
    python cb_pdf.py --config path/to/config.md   # Use a custom config file
"""

import sys
import os
import re
import subprocess
import platform
import argparse
import importlib

# ── Windows UTF-8 fix ─────────────────────────────────────────────────────────
# Default Windows console uses GBK/CP936 which can't encode box-drawing chars.
# Reconfigure stdout/stderr to UTF-8 (with '?' replacement for any remainder).
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass  # Python < 3.7 — reconfigure not available

# ── Frozen-executable detection ──────────────────────────────────────────────
# PyInstaller sets sys.frozen = True and bundles all dependencies inside the
# .exe. pip does not exist in that context — skip all install logic.
IS_FROZEN = getattr(sys, "frozen", False)

# ─────────────────────────────────────────────
# Config file name & default template
# ─────────────────────────────────────────────
# When running as a frozen .exe, resolve config relative to the exe's own
# directory so the user edits the file sitting next to the exe, not wherever
# they happen to launch it from.
if IS_FROZEN:
    _BASE_DIR = os.path.dirname(sys.executable)
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DEFAULT_CONFIG_FILE = os.path.join(_BASE_DIR, "pdf_config.md")

DEFAULT_CONFIG_TEMPLATE = """\
# PDF Combiner Configuration
<!-- Edit this file, then run:  python cb_pdf.py -->

## Output File
combined_output.pdf

## Input Files (in order)
1. chapter1.pdf
2. chapter2.pdf
3. chapter3.pdf
"""


# ─────────────────────────────────────────────
# Environment detection & dependency installer
# ─────────────────────────────────────────────

def detect_environment() -> dict:
    """
    Detect and display the full Python runtime environment.

    Checks
    ------
    • Python version (enforces 3.7+)
    • Virtual-env type: venv / conda / pipenv / poetry / system
    • pip availability and version
    • OS name, release, architecture
    • Admin / root privilege
    • Working directory
    """
    py_ver = sys.version_info
    py_str = f"{py_ver.major}.{py_ver.minor}.{py_ver.micro}"
    bits   = platform.architecture()[0]          # '64bit' or '32bit'

    # ── Virtual-environment type ──────────────────────────────────────────────
    venv_type = "system Python"
    venv_path = ""

    if os.environ.get("CONDA_DEFAULT_ENV"):
        venv_type = "conda"
        venv_path = os.environ.get("CONDA_DEFAULT_ENV", "")
    elif os.environ.get("PIPENV_ACTIVE"):
        venv_type = "pipenv"
        venv_path = os.environ.get("VIRTUAL_ENV", "")
    elif os.environ.get("POETRY_ACTIVE") or os.environ.get("POETRY_VIRTUALENVS_PATH"):
        venv_type = "poetry"
        venv_path = os.environ.get("VIRTUAL_ENV", "")
    elif os.environ.get("VIRTUAL_ENV"):
        venv_type = "venv / virtualenv"
        venv_path = os.environ["VIRTUAL_ENV"]
    elif hasattr(sys, "real_prefix") or (
        hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix
    ):
        venv_type = "venv"
        venv_path = sys.prefix

    in_venv = venv_type != "system Python"

    # ── pip availability & version ────────────────────────────────────────────
    # Frozen .exe bundles everything; pip is absent by design — skip the check.
    if IS_FROZEN:
        pip_ok      = None          # N/A — not applicable in a bundle
        pip_version = "n/a (bundled .exe)"
        venv_type   = "PyInstaller bundle"
        in_venv     = True          # treat as isolated env so --user is never tried
    else:
        pip_result  = subprocess.run(
            [sys.executable, "-m", "pip", "--version"],
            capture_output=True, text=True,
        )
        pip_ok      = pip_result.returncode == 0
        pip_version = pip_result.stdout.split()[1] if pip_ok else "not found"

    # ── Admin / elevated privilege ────────────────────────────────────────────
    is_admin = False
    try:
        if platform.system() == "Windows":
            import ctypes
            is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        else:
            is_admin = os.getuid() == 0
    except Exception:
        pass

    info = {
        "python_version": py_str,
        "python_bits":    bits,
        "executable":     sys.executable,
        "venv_type":      venv_type,
        "venv_path":      venv_path,
        "in_venv":        in_venv,
        "platform":       platform.platform(),
        "os":             platform.system(),
        "os_release":     platform.release(),
        "arch":           platform.machine(),
        "pip_ok":         pip_ok,
        "pip_version":    pip_version,
        "is_admin":       is_admin,
        "is_frozen":      IS_FROZEN,
        "cwd":            os.getcwd(),
    }

    # ── Pretty-print ──────────────────────────────────────────────────────────
    env_label = venv_type + (f"  ({venv_path})" if venv_path else "")
    if IS_FROZEN:
        pip_label = "n/a  (bundled .exe)"
    else:
        pip_label = f"{pip_version} ✓" if pip_ok else "not found ✗"

    print("┌─ Environment ───────────────────────────────────────────────────")
    print(f"│  Python      : {py_str}  ({bits})")
    print(f"│  Executable  : {sys.executable}")
    print(f"│  Environment : {env_label}")
    print(f"│  pip         : {pip_label}")
    print(f"│  OS          : {platform.system()} {platform.release()}  [{platform.machine()}]")
    print(f"│  Admin/Root  : {'yes' if is_admin else 'no'}")
    print(f"│  Working dir : {os.getcwd()}")
    print("└─────────────────────────────────────────────────────────────────")

    # ── Minimum version guard ─────────────────────────────────────────────────
    if py_ver < (3, 7):
        print(f"\n  ERROR: Python 3.7 or newer is required (you have {py_str}).")
        print("  Please upgrade Python: https://www.python.org/downloads/\n")
        sys.exit(1)

    # Only warn about missing pip when NOT running as a frozen bundle
    if not IS_FROZEN and not pip_ok:
        print("\n  WARNING: pip was not found for this interpreter.")
        print("  Try:  python -m ensurepip --upgrade")
        print("  Or:   https://pip.pypa.io/en/stable/installation/\n")

    return info


def _pip_install(package: str, env_info: dict | None = None) -> bool:
    """
    Install *package* using the best strategy for the current environment.

    Strategy order
    --------------
    1. conda install  (when inside a conda environment)
    2. pip install    (standard)
    3. pip install --user  (fallback when not in a venv and not admin/root)

    Returns True on success, False if every strategy failed.
    """
    strategies: list[list[str]] = []

    # conda first when applicable
    if env_info and env_info.get("venv_type") == "conda":
        conda_exe = (
            os.environ.get("CONDA_EXE")
            or os.environ.get("CONDA_PYTHON_EXE", "").replace("python", "conda")
            or "conda"
        )
        strategies.append([conda_exe, "install", "-y", "-q", package])

    # standard pip
    strategies.append([sys.executable, "-m", "pip", "install", "--quiet", package])

    # --user fallback: useful when not in a venv and no elevated rights
    if env_info and not env_info.get("in_venv") and not env_info.get("is_admin"):
        strategies.append(
            [sys.executable, "-m", "pip", "install", "--quiet", "--user", package]
        )

    last_err = ""
    for cmd in strategies:
        label = " ".join(cmd[:3]) + " …"
        print(f"  → {label}", end=" ", flush=True)
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print("done ✓")
            return True
        print("failed")
        last_err = (result.stderr or result.stdout).strip()

    # All strategies failed
    if last_err:
        print(f"  Last error: {last_err}")
    return False


def ensure_dependencies(env_info: dict | None = None) -> None:
    """
    Verify required packages are present; install missing ones automatically.

    Preference order: pypdf (modern)  >  PyPDF2 (legacy)
    After a successful install the import is re-attempted to confirm it works.

    When running as a PyInstaller frozen .exe, all dependencies are already
    bundled — skip pip entirely and just verify the import works.
    """
    print("\n● Checking dependencies …")

    # ── Frozen .exe: dependencies are bundled — no pip needed ────────────────
    if IS_FROZEN:
        for import_name in ("pypdf", "PyPDF2"):
            try:
                importlib.import_module(import_name)
                print(f"  ✓ {import_name} bundled in .exe")
                return
            except ImportError:
                pass
        # Should never happen if PyInstaller spec is correct
        print("  ERROR: PDF library missing from bundle.")
        print("  Rebuild the .exe with:  pyinstaller --onefile cb_pdf.py")
        sys.exit(1)

    # ── Try import first — succeeds for any bundler even if IS_FROZEN is False ──
    candidates = [("pypdf", "pypdf"), ("PyPDF2", "PyPDF2")]

    for _pkg, import_name in candidates:
        try:
            importlib.import_module(import_name)
            print(f"  ✓ {import_name} is already installed")
            return
        except ImportError:
            pass

    # ── Import failed; need pip to install ────────────────────────────────────
    if env_info and not env_info.get("pip_ok"):
        print("  ERROR: pip is unavailable — cannot auto-install packages.")
        print("  Please install pip first, then re-run this script.\n")
        sys.exit(1)

    # Nothing found — install pypdf
    print("  ✗ No PDF library found — will install 'pypdf'")
    success = _pip_install("pypdf", env_info)

    if not success:
        print("\n  Auto-install failed. Please install manually:")
        if env_info and env_info.get("in_venv"):
            print("    pip install pypdf")
        elif env_info and not env_info.get("is_admin"):
            print("    pip install --user pypdf")
        else:
            print("    pip install pypdf")
        print("  Docs: https://pypdf.readthedocs.io/\n")
        sys.exit(1)

    # Verify the install actually works in this process
    try:
        importlib.import_module("pypdf")
        print("  ✓ pypdf installed and verified successfully")
    except ImportError:
        print("  WARNING: pypdf was installed but cannot be imported yet.")
        print("  This can happen if pip installed into a different prefix.")
        print("  Try closing and re-opening your terminal, then run again.\n")
        sys.exit(1)


def get_pdf_modules():
    """Return (PdfWriter, PdfReader) from whichever PDF library is available."""
    try:
        from pypdf import PdfWriter, PdfReader
        return PdfWriter, PdfReader
    except ImportError:
        pass
    try:
        from PyPDF2 import PdfWriter, PdfReader  # type: ignore[no-redef]
        return PdfWriter, PdfReader
    except ImportError:
        print("ERROR: Neither 'pypdf' nor 'PyPDF2' is available.")
        sys.exit(1)


# ─────────────────────────────────────────────
# Config file helpers
# ─────────────────────────────────────────────

def create_config(path: str) -> None:
    """Write a sample config file to *path*."""
    if os.path.exists(path):
        ans = input(f"  '{path}' already exists. Overwrite? [y/N] ").strip().lower()
        if ans != "y":
            print("  Skipped.")
            return
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(DEFAULT_CONFIG_TEMPLATE)
    print(f"  ✓ Config written → {path}")


def parse_config(path: str) -> tuple[str, list[str]]:
    """
    Parse the Markdown config file.

    Expected sections
    -----------------
    ## Output File
    some_output.pdf

    ## Input Files (in order)
    1. file_a.pdf
    2. file_b.pdf
    ...

    Returns (output_filename, [input_filename, …])
    """
    if not os.path.exists(path):
        print(f"\n  Config file '{path}' not found.")
        print("  Run  python cb_pdf.py --init  to create a sample, then edit it.\n")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as fh:
        content = fh.read()

    # ── Output file ──────────────────────────────────────────────────────────
    output_match = re.search(
        r"##\s+Output\s+File\s*\n+\s*([^\n#]+)",
        content,
        re.IGNORECASE,
    )
    if not output_match:
        print("ERROR: 'Output File' section not found in config.")
        sys.exit(1)
    output_file = output_match.group(1).strip()

    # ── Input files ───────────────────────────────────────────────────────────
    # Grab everything after "## Input Files" heading until next heading / EOF
    input_section_match = re.search(
        r"##\s+Input\s+Files[^\n]*\n([\s\S]*?)(?=\n##|\Z)",
        content,
        re.IGNORECASE,
    )
    if not input_section_match:
        print("ERROR: 'Input Files' section not found in config.")
        sys.exit(1)

    input_files: list[str] = []
    for line in input_section_match.group(1).splitlines():
        line = line.strip()
        # Accept both  "1. file.pdf"  and  "- file.pdf"  and plain "file.pdf"
        m = re.match(r"^(?:\d+\.\s*|-\s*)?(.+\.pdf\s*)$", line, re.IGNORECASE)
        if m:
            fname = m.group(1).strip()
            # Skip template placeholders
            if fname.lower() not in {"chapter1.pdf", "chapter2.pdf", "chapter3.pdf"}:
                input_files.append(fname)

    # If all lines were placeholders (user hasn't edited yet), keep them so the
    # script reports a clear "file not found" message rather than "no files".
    if not input_files:
        for line in input_section_match.group(1).splitlines():
            line = line.strip()
            m = re.match(r"^(?:\d+\.\s*|-\s*)?(.+\.pdf\s*)$", line, re.IGNORECASE)
            if m:
                input_files.append(m.group(1).strip())

    return output_file, input_files


# ─────────────────────────────────────────────
# Core: combine PDFs
# ─────────────────────────────────────────────

def combine_pdfs(input_files: list[str], output_file: str) -> None:
    """Merge *input_files* (in order) into *output_file*."""
    PdfWriter, PdfReader = get_pdf_modules()

    # ── Validate inputs ───────────────────────────────────────────────────────
    missing = [f for f in input_files if not os.path.exists(f)]
    if missing:
        print("\n  ERROR: The following input file(s) were not found:")
        for f in missing:
            print(f"    ✗  {f}")
        print("\n  Hint: make sure the PDF files are in the working directory, or")
        print("        use absolute paths in pdf_config.md.\n")
        sys.exit(1)

    # ── Merge ─────────────────────────────────────────────────────────────────
    writer = PdfWriter()
    total_pages = 0

    print(f"\n● Merging {len(input_files)} file(s) …")
    for pdf_path in input_files:
        reader = PdfReader(pdf_path)
        pages = len(reader.pages)
        for page in reader.pages:
            writer.add_page(page)
        total_pages += pages
        print(f"  ✓  {pdf_path}  ({pages} page{'s' if pages != 1 else ''})")

    # ── Write output ──────────────────────────────────────────────────────────
    out_dir = os.path.dirname(output_file)
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    with open(output_file, "wb") as fh:
        writer.write(fh)

    size_kb = os.path.getsize(output_file) / 1024
    print(f"\n✔  Done!  →  {output_file}")
    print(f"   Total pages : {total_pages}")
    print(f"   File size   : {size_kb:.1f} KB\n")


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="cb_pdf.py",
        description="Combine multiple PDF files into one using a Markdown config.",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help=f"Create a sample '{DEFAULT_CONFIG_FILE}' and exit.",
    )
    parser.add_argument(
        "--config",
        metavar="FILE",
        default=DEFAULT_CONFIG_FILE,
        help=f"Path to the Markdown config file (default: {DEFAULT_CONFIG_FILE}).",
    )
    args = parser.parse_args()

    print("\n╔══════════════════════════════════════════════╗")
    print("║           cb_pdf — PDF Combiner              ║")
    print("╚══════════════════════════════════════════════╝\n")

    env_info = detect_environment()

    # ── --init mode ───────────────────────────────────────────────────────────
    if args.init:
        print(f"\n● Creating config file: {args.config}")
        create_config(args.config)
        print(f"\n  Edit '{args.config}', set your file names, then run:\n")
        print(f"    python cb_pdf.py\n")
        return

    # ── Normal mode ───────────────────────────────────────────────────────────
    ensure_dependencies(env_info)

    print(f"\n● Reading config: {args.config}")
    output_file, input_files = parse_config(args.config)

    print(f"\n  Output : {output_file}")
    print(f"  Inputs ({len(input_files)}):")
    for i, f in enumerate(input_files, 1):
        exists = "✓" if os.path.exists(f) else "✗ (not found)"
        print(f"    {i:>2}. {f}  {exists}")

    combine_pdfs(input_files, output_file)


if __name__ == "__main__":
    main()
