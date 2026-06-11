"""Render an input mesh and the reconstructed STEP side by side (matplotlib)."""
from __future__ import annotations

import numpy as np


def render_comparison(input_tm, output_tm, out_path, labels=("INPUT", "OUTPUT")):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fig = plt.figure(figsize=(12, 6))
    for idx, (m, lab) in enumerate(zip((input_tm, output_tm), labels)):
        ax = fig.add_subplot(1, 2, idx + 1, projection="3d")
        ax.add_collection3d(Poly3DCollection(
            m.vertices[m.faces], facecolor="#9ec5fe",
            edgecolor="#1c3d6b", linewidths=0.15))
        ctr = m.vertices.mean(axis=0)
        r = (m.vertices.max(axis=0) - m.vertices.min(axis=0)).max() / 2
        for setlim, c in zip((ax.set_xlim, ax.set_ylim, ax.set_zlim), ctr):
            setlim(c - r, c + r)
        ax.set_title(lab, fontsize=11)
        ax.view_init(elev=25, azim=-60)
        try:
            ax.set_box_aspect((1, 1, 1))
        except Exception:
            pass
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    return fig
