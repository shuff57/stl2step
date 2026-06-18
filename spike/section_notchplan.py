"""Plan-view (XY) bore outline zoomed on the 0deg notch at three heights near the top — shows how the
notch's angular shape evolves with z. SOURCE vs REBUILD. The 2.08mm residual is at z~7.98, so compare
z6.2 (groove peak) / z7.0 / z8.0 to see the notch outer wall taper.
Run: PYTHONUTF8=1 python -u spike/section_notchplan.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
ZS = [6.2, 7.0, 8.0]


def load(p):
    m = trimesh.load(os.path.join(HERE, p), force="mesh")
    m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]])
    return m


def bore_outline(m, zc):
    segs = trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, zc])
    out = []
    for s in segs:
        r = np.hypot(s[:, 0], s[:, 1])
        if (r > 68).all() and (r < 78).all():
            out.append(s[:, :2])
    return out


src = load("source_flange.stl"); reb = load("outputs_flange/assembly.stl")
fig, axes = plt.subplots(1, len(ZS), figsize=(5 * len(ZS), 5.4))
for ax, zc in zip(axes, ZS):
    for m, col, nm in [(src, "#d9822b", "SOURCE"), (reb, "#2b7fd9", "REBUILD")]:
        first = True
        for seg in bore_outline(m, zc):
            ax.plot(seg[:, 0], seg[:, 1], color=col, lw=1.4, label=(nm if first else None)); first = False
    th = np.linspace(-np.pi / 6, np.pi / 6, 100)
    ax.plot(72 * np.cos(th), 72 * np.sin(th), color="#ccc", ls=":", lw=.6)
    ax.plot(75 * np.cos(th), 75 * np.sin(th), color="#ccc", ls=":", lw=.6)
    for a in (-7.5, 0, 7.5):
        ax.plot([70 * np.cos(np.radians(a)), 78 * np.cos(np.radians(a))],
                [70 * np.sin(np.radians(a)), 78 * np.sin(np.radians(a))], color="#eee", lw=.5)
    ax.set_aspect("equal"); ax.set_xlim(70, 78); ax.set_ylim(-12, 12)
    ax.set_title(f"z={zc}"); ax.legend(loc="upper right", fontsize=8); ax.grid(alpha=.2)
fig.suptitle("FLANGE 0deg notch — plan outline vs z (r72/r75 dotted, +-7.5deg arc edges) — src vs reb")
plt.tight_layout(); plt.savefig(os.path.join(HERE, "section_notchplan.png"), dpi=125)
print("wrote spike/section_notchplan.png")
