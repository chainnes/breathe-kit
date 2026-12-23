from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "dashboard"


def test_dashboard_files_exist():
    for relative in (
        "index.html",
        "css/styles.css",
        "js/app.js",
        "js/aqi.js",
        "js/synthetic.js",
        "favicon.svg",
    ):
        assert (DASHBOARD / relative).is_file()


def test_dashboard_copy_is_english_and_mentions_synthetic():
    html = (DASHBOARD / "index.html").read_text(encoding="utf-8")
    assert 'lang="en"' in html
    assert "synthetic" in html.lower()
    assert "Kit setup guide" in html
    assert "Dark mode" in html
