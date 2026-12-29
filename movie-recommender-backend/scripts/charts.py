"""The common look of all charts."""

from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure

# Always used in this order. Neighbours are also distinct for colour-blind readers.
COLORS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
MUTED = "#666666"


def style(axis: Axes, title: str, grid: str | None = "y") -> None:
    axis.set_title(title, loc="left", fontsize=11, fontweight="bold")
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines["left" if grid == "y" else "bottom"].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color("#c4c4c4")
    axis.tick_params(length=0, colors=MUTED)
    axis.xaxis.label.set_color(MUTED)
    axis.yaxis.label.set_color(MUTED)
    if grid:
        axis.grid(axis=grid, color="#e6e6e6", linewidth=0.8)
    axis.set_axisbelow(True)


def save(figure: Figure, path: Path, note: str, warning: str = "", top: float = 1.0) -> None:
    """The note says where the numbers come from, also when the image is copied elsewhere."""
    height = figure.get_figheight()
    figure.text(0.012, 0.1 / height, note, color=MUTED, fontsize=9)
    if warning:
        figure.text(
            *(0.99, 1 - 0.25 / height), warning, color="#dc3c3d", ha="right", fontweight="bold"
        )
    figure.tight_layout(rect=(0, 0.3 / height, 1, top), h_pad=2.5, w_pad=2)
    figure.savefig(path, dpi=150, facecolor="white")
