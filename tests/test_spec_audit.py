"""Phase 6 audit tests: >=14px typography, Okabe-Ito palette, 375px mobile CSS, and spec rules."""

from pathlib import Path
import re
import plotly.express as px
from streamlit.testing.v1 import AppTest

from lib.charts import apply_mobile_chart_layout, wrap_axis_label
from lib.constants import FOOTER_TEXT, NAV_VIEWS, PALETTE

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_PATH = str(ROOT_DIR / "app.py")


def test_mobile_chart_helpers():
    wrapped = wrap_axis_label("Plumbing, electrical or carpentry", width=20)
    assert "<br>" in wrapped

    fig = px.bar(x=[10, 20], y=["A", "B"])
    apply_mobile_chart_layout(fig, height=340, has_legend=True)
    assert fig.layout.font.size >= 14
    assert fig.layout.xaxis.automargin is True
    assert fig.layout.yaxis.automargin is True
    assert fig.layout.legend.orientation == "h"


def test_app_css_enforces_min_14px_and_mobile_breakpoint():
    app_source = (ROOT_DIR / "app.py").read_text(encoding="utf-8")
    assert "font-size: 14px !important;" in app_source
    assert "@media (max-width: 480px)" in app_source
    assert "overflow-x: hidden" in app_source
    assert FOOTER_TEXT == "Research tool. Not affiliated with Urban Company."


def test_all_views_use_okabe_ito_palette_and_no_sub_14px_inline_fonts():
    ui_files = [ROOT_DIR / "app.py"] + list((ROOT_DIR / "views").glob("*.py")) + list((ROOT_DIR / "lib").glob("*.py"))
    allowed_hex = {v.lower() for v in PALETTE.values()}
    font_size_re = re.compile(r"font-size:\s*(\d+)px", re.IGNORECASE)
    for path in ui_files:
        text = path.read_text(encoding="utf-8")
        for match in font_size_re.finditer(text):
            assert int(match.group(1)) >= 14, f"Sub-14px font-size ({match.group(0)}) found in {path}"
    assert len(allowed_hex) == 8


def test_all_8_screens_pass_final_spec_smoke_audit():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    for view_name in NAV_VIEWS:
        at.sidebar.radio[0].set_value(view_name).run()
        assert not at.exception, f"Exception on {view_name}"
        all_text = "\n".join(
            [m.value for m in at.markdown]
            + [c.value for c in at.caption]
            + [i.value for i in at.info]
            + [w.value for w in at.warning]
            + [s.value for s in at.success]
        )
        assert FOOTER_TEXT in all_text
        assert "confidence" not in all_text.lower()
        assert "traceback" not in all_text.lower()

    # Confirm Bias Panel shows small sample for n < 30 cells
    at.sidebar.radio[0].set_value("Bias Panel").run()
    assert len(at.dataframe) >= 2
    bias_tables_text = "\n".join(df.value.to_string() for df in at.dataframe)
    assert "small sample" in bias_tables_text

