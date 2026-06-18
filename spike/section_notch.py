"""Horizontal sections (plan view, XY) of the flange bore at two heights, SOURCE vs REBUILD — shows
the notch count / angle / width / depth directly (the bore inner outline with the notch bumps).
The sawn outline beats angular sampling (which the square plate edge + groove contaminate).
Run: PYTHONUTF8=1 python -u spike/section_notch.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))


def load(p):
    m = trimesh.load(os.path.join(HERE, p), force="mesh")
    m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]])
    return m


def bore_outline(m, zc):
    segs = trimesh.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, zc])
    out = []
    for s in segs:                                   # keep segments in the bore ring (r 68..78)
        r = np.hypot(s[:, 0], s[:, 1])
        if (r > 68).all() and (r < 78).all():
            out.append(s[:, :2])
    return out


src = load("source_flange.stl"); reb = load("outputs_flange/assembly.stl")
fig, axes = plt.subplots(1, 2, figsize=(13, 6.6))
for ax, zc, lab in [(axes[0], 2.0, "z=2.0 (below groove)"), (axes[1], 7.0, "z=7.0 (groove)")]:
    for m, col, nm in [(src, "#d9822b", "SOURCE"), (reb, "#2b7fd9", "REBUILD")]:
        first = True
        for seg in bore_outline(m, zc):
            ax.plot(seg[:, 0], seg[:, 1], color=col, lw=1.3, label=(nm if first else None)); first = False
    th = np.linspace(0, 2*np.pi, 200)
    ax.plot(72*np.cos(th), 72*np.sin(th), color="#ccc", ls=":", lw=.6)
    ax.plot(75*np.cos(th), 75*np.sin(th), color="#ccc", ls=":", lw=.6)
    for a in (0, 90, 180, 270):
        ax.plot([0, 80*np.cos(np.radians(a))], [0, 80*np.sin(np.radians(a))], color="#eee", lw=.4)
    ax.set_aspect("equal"); ax.set_xlim(-80, 80); ax.set_ylim(-80, 80)
    ax.set_title(f"FLANGE bore plan — {lab}"); ax.legend(loc="upper right", fontsize=8); ax.grid(alpha=.2)
fig.suptitle("FLANGE bore+notch horizontal section (plan view) — source vs rebuild  [r72/r75 dotted]")
plt.tight_layout(); plt.savefig(os.path.join(HERE, "section_notch.png"), dpi=120)
print("wrote spike/section_notch.png")
