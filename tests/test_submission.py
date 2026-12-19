"""Checks for the instructor's submission and deployment rules (SPEC Section 13)."""

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_PATH = REPO_ROOT / "app.py"

# Code the running app can import: it must use only packages in requirements.txt.
APP_SIDE_FILES = ["app.py"]
APP_SIDE_DIRECTORIES = ["thermo", "ui", "game", "analysis", "realworld"]
# Code that never runs in the deployed app: requirements-dev.txt may supply packages.
DEV_SIDE_DIRECTORIES = ["tools", "tests"]
# Folders whose modules run inside the app and therefore must not write files.
NO_WRITE_FILES = ["app.py"]
NO_WRITE_DIRECTORIES = ["thermo", "ui", "game", "realworld"]

LOCAL_MODULES = {"app", "thermo", "ui", "game", "analysis", "realworld", "tools", "tests", "helpers", "browser",
                 "test_browser_flight_page"}
DEV_ONLY_PACKAGES = {"pytest", "reportlab", "pypdf"}
# Import name -> pip distribution name, for packages whose names differ.
DISTRIBUTION_NAMES = {"PIL": "pillow", "yaml": "pyyaml"}
WINDOWS_ONLY_MODULES = {"winreg", "msvcrt", "winsound", "_winapi", "win32api", "win32con", "pywintypes"}
FILE_WRITING_METHODS = {"write_text", "write_bytes", "savefig", "to_csv", "to_excel", "mkdir", "makedirs", "touch"}

REQUIREMENT_LINE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\s*>=\s*[0-9][0-9A-Za-z.]*$")
ABSOLUTE_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|/(?:Users|home)/")
BACKSLASH_PATH_LITERAL = re.compile(r"\w\\\w[\w\\]*\.(?:py|md|txt|csv|png|pdf|json|toml)\b")
SECRET_PATTERNS = re.compile(r"sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|xox[bp]-[A-Za-z0-9-]{10,}")


def python_files(files=(), directories=()):
    """Return the existing .py files among the given repo-relative files and folders."""
    paths = [REPO_ROOT / name for name in files if (REPO_ROOT / name).is_file()]
    for directory in directories:
        paths.extend(sorted((REPO_ROOT / directory).rglob("*.py")))
    return [path for path in paths if "__pycache__" not in path.parts]


def all_source_files():
    """Return every .py, .js and .html file plus the requirements files and README."""
    named = [REPO_ROOT / name for name in ("README.md", "requirements.txt", "requirements-dev.txt")]
    scripts = sorted(path for directory in APP_SIDE_DIRECTORIES for suffix in ("*.js", "*.html")
                     for path in (REPO_ROOT / directory).rglob(suffix) if "vendor" not in path.parts)
    return python_files(["app.py"], APP_SIDE_DIRECTORIES + DEV_SIDE_DIRECTORIES) + scripts + named


def imported_modules(path):
    """Return the absolute imports in a file, as dotted module names."""
    modules = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module)
    return modules


def third_party_imports(paths):
    """Return the top-level third-party packages imported by the given files."""
    packages = set()
    for path in paths:
        for module in imported_modules(path):
            top = module.split(".")[0]
            if top not in sys.stdlib_module_names and top not in LOCAL_MODULES and top != "__future__":
                packages.add(DISTRIBUTION_NAMES.get(top, top))
    return {normalize(name) for name in packages}


def normalize(name):
    """Normalize a package name the way pip compares them."""
    return re.sub(r"[-_.]+", "-", name).lower()


def requirement_names(filename):
    """Return the package names listed in a requirements file."""
    names = set()
    for line in (REPO_ROOT / filename).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "-r")):
            names.add(normalize(re.match(r"[A-Za-z0-9._-]+", line).group(0)))
    return names


# --- 1. Entry point -----------------------------------------------------------


def test_entry_point_is_app_py_at_the_repo_root():
    assert APP_PATH.is_file()
    assert not (REPO_ROOT / "ui" / "app.py").exists()


def test_app_runs_when_launched_the_way_streamlit_run_does(tmp_path):
    """Run app.py in a clean interpreter started outside the repo.

    `python -I` drops the current folder and PYTHONPATH from sys.path, so the only
    route to `import thermo` is the script folder that `streamlit run` inserts
    (streamlit/web/bootstrap.py, _fix_sys_path). The test adds exactly that folder.
    """
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(APP_PATH.parent)!r})\n"
        "from streamlit.testing.v1 import AppTest\n"
        f"app = AppTest.from_file({str(APP_PATH)!r}).run(timeout=60)\n"
        "assert not app.exception, [error.message for error in app.exception]\n"
        "print('titles:', [title.value for title in app.title])\n"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=180
    )
    assert completed.returncode == 0, completed.stderr
    assert "Jet Engine Test Cell" in completed.stdout


# --- 2. Requirements files ----------------------------------------------------


def test_requirements_has_one_pinned_package_per_line():
    lines = [line.strip() for line in (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()]
    packages = [line for line in lines if line]
    assert packages
    for line in packages:
        assert REQUIREMENT_LINE.match(line), f"not 'package>=version': {line!r}"


def test_requirements_list_every_package_the_app_imports():
    app_imports = third_party_imports(python_files(APP_SIDE_FILES, APP_SIDE_DIRECTORIES))
    assert app_imports, "found no third-party imports; is the scan broken?"
    assert app_imports <= requirement_names("requirements.txt")


def test_dev_only_tools_are_in_requirements_dev():
    runtime = requirement_names("requirements.txt")
    development = requirement_names("requirements-dev.txt")
    assert not runtime & DEV_ONLY_PACKAGES
    assert DEV_ONLY_PACKAGES <= development
    dev_lines = (REPO_ROOT / "requirements-dev.txt").read_text(encoding="utf-8").splitlines()
    assert "-r requirements.txt" in [line.strip() for line in dev_lines]
    dev_imports = third_party_imports(python_files(directories=DEV_SIDE_DIRECTORIES))
    assert dev_imports <= runtime | development


def test_requirements_scan_detects_a_missing_package(tmp_path):
    """Guard the scanner itself: an unlisted import must be reported."""
    sample = tmp_path / "sample.py"
    sample.write_text("import numpy\nimport not_a_listed_package.sub\nfrom thermo import run_cycle\n")
    assert third_party_imports([sample]) == {"numpy", "not-a-listed-package"}


# --- 3. Deployment-safe code --------------------------------------------------


def test_no_absolute_paths_in_source_files():
    for path in all_source_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if path.name == "test_submission.py" and "re.compile" in line:
                continue  # the patterns themselves
            assert not ABSOLUTE_PATH.search(line), f"{path.relative_to(REPO_ROOT)}:{number}: {line.strip()}"


def test_no_windows_only_code():
    for path in python_files(["app.py"], APP_SIDE_DIRECTORIES + DEV_SIDE_DIRECTORIES):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        modules = {module.split(".")[0] for module in imported_modules(path)}
        assert not modules & WINDOWS_ONLY_MODULES, path.name
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr != "startfile", f"os.startfile is Windows-only ({path.name})"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not BACKSLASH_PATH_LITERAL.search(node.value), f"backslash path in {path.name}"


def module_exists_with_exact_case(module, root=REPO_ROOT):
    """Return whether a dotted local module matches folder and file names exactly.

    Windows and macOS ignore case when opening files, so a check through the file
    system would pass there; comparing against directory listings does not.
    """
    folder = root
    for part in module.split("."):
        entries = os.listdir(folder)
        if part in entries and (folder / part).is_dir():
            folder = folder / part
        elif f"{part}.py" in entries:
            return True
        else:
            return False
    return True


def test_local_imports_match_file_name_case():
    """Linux file names are case-sensitive, so a case mismatch would only fail there."""
    for path in python_files(["app.py"], APP_SIDE_DIRECTORIES + DEV_SIDE_DIRECTORIES):
        for module in imported_modules(path):
            if module.split(".")[0] in LOCAL_MODULES - {"helpers", "browser", "test_browser_flight_page"}:  # files in tests/
                assert module_exists_with_exact_case(module), f"{path.name}: import {module}"


def test_case_check_rejects_a_wrong_case_import():
    assert module_exists_with_exact_case("thermo.engine")
    assert not module_exists_with_exact_case("thermo.Engine")
    assert not module_exists_with_exact_case("Thermo.engine")


def test_no_secrets_in_the_repo():
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".streamlit/secrets.toml" in [line.strip() for line in gitignore]
    assert not (REPO_ROOT / ".streamlit" / "secrets.toml").exists()
    for path in all_source_files():
        assert not SECRET_PATTERNS.search(path.read_text(encoding="utf-8")), path.name


def test_app_side_code_does_not_write_files():
    for path in python_files(NO_WRITE_FILES, NO_WRITE_DIRECTORIES):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            if isinstance(function, ast.Attribute):
                assert function.attr not in FILE_WRITING_METHODS, f"{path.name} calls {function.attr}()"
            if isinstance(function, ast.Name) and function.id == "open":
                modes = node.args[1:2] + [keyword.value for keyword in node.keywords if keyword.arg == "mode"]
                for mode in modes:
                    assert isinstance(mode, ast.Constant) and not set(str(mode.value)) & set("wax+"), (
                        f"{path.name} opens a file for writing"
                    )


# --- 4. Source-code PDF and 5. README -----------------------------------------


def test_pdf_export_tool_exists():
    assert (REPO_ROOT / "tools" / "export_code_pdf.py").is_file()


def test_source_files_are_ascii_so_the_pdf_prints_them_exactly():
    """Characters outside the PDF font's set would print as <U+XXXX> placeholders."""
    for path in all_source_files():
        text = path.read_text(encoding="utf-8")
        bad = [(number, line) for number, line in enumerate(text.splitlines(), 1) if not line.isascii()]
        assert not bad, f"{path.relative_to(REPO_ROOT)}: first non-ASCII line {bad[0]}"


def test_readme_has_run_instructions_python_version_and_link_placeholders():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "streamlit run app.py" in readme
    assert "pip install -r requirements.txt" in readme
    assert re.search(r"Python 3\.\d+\.\d+", readme)
    assert re.search(r"\*\*Live app:\*\*", readme)
    assert re.search(r"\*\*GitHub repository:\*\*", readme)
