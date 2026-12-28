"""
Every dashboard page imports, and the ones in the app's menu run on the dummy
data without errors (Streamlit's own test runner, no browser needed).
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGES_DIR = ROOT / "streamlit_app" / "pages"

PAGE_MODULES = sorted(
    ".".join(p.relative_to(ROOT / "streamlit_app").with_suffix("").parts)
    for p in PAGES_DIR.rglob("*.py")
    if p.name != "__init__.py"
)

MENU = [
    "Home",
    "Grid Metric Dashboard",
    "Enphase 15-Min Analytics",
    "Enphase Simple Analytics",
    "Kaatru Weather Dashboard",
    "Open Weather Dashboard",
]


@pytest.mark.parametrize("module", PAGE_MODULES)
def test_page_module_imports(module):
    import importlib

    importlib.import_module(module)


@pytest.mark.db
@pytest.mark.parametrize("page", MENU)
def test_dashboard_runs_without_errors(loaded_db, page):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app" / "app.py"), default_timeout=180)
    at.run()
    assert not at.exception, [e.message for e in at.exception]

    at.sidebar.selectbox[0].select(page).run()
    assert not at.exception, [e.message for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    if page != "Home":
        assert "No data available in the database" not in " ".join(m.value for m in at.markdown)
