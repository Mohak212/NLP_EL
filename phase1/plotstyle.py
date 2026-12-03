"""Common matplotlib style. Note: matplotlib cannot shape Indic conjuncts correctly, so plots use
English labels only; Kannada examples are shown in the report tables instead."""

import matplotlib.pyplot as plt


def setup_fonts() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "figure.facecolor": "white",
        "savefig.bbox": "tight",
    })
