"""Shared colour-blind-safe Plotly layout and mobile label wrapping helpers."""

import textwrap
from typing import Any, Dict, Optional, Sequence


def wrap_axis_label(label: str, width: int = 20) -> str:
    """Wrap long axis labels onto multiple lines using <br> for 375px mobile screens."""
    text = str(label or "").strip()
    if len(text) <= width:
        return text
    return "<br>".join(textwrap.wrap(text, width=width))


def apply_mobile_chart_layout(
    fig: Any,
    height: int = 340,
    has_legend: bool = False,
    x_range: Optional[Sequence[float]] = None,
    y_range: Optional[Sequence[float]] = None,
    x_dtick: Optional[int] = None,
) -> Any:
    """Apply >=14px typography, Okabe-Ito-safe margins, and 375px-friendly top legends."""
    layout_kwargs: Dict[str, Any] = {
        "height": height,
        "font": {"size": 14},
        "margin": {"l": 10, "r": 18, "t": 55 if has_legend else 20, "b": 35},
    }
    if has_legend:
        layout_kwargs["legend"] = {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "font": {"size": 14},
        }
    else:
        layout_kwargs["showlegend"] = False

    xaxis_cfg: Dict[str, Any] = {"automargin": True, "tickfont": {"size": 14}}
    if x_range is not None:
        xaxis_cfg["range"] = list(x_range)
    if x_dtick is not None:
        xaxis_cfg["dtick"] = x_dtick

    yaxis_cfg: Dict[str, Any] = {"automargin": True, "tickfont": {"size": 14}}
    if y_range is not None:
        yaxis_cfg["range"] = list(y_range)

    layout_kwargs["xaxis"] = xaxis_cfg
    layout_kwargs["yaxis"] = yaxis_cfg
    fig.update_layout(**layout_kwargs)
    return fig

