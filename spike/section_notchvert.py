"""Vertical (r,z) sections through a NOTCH at several angles around its center (0deg): the notch
center (0), the +-5deg hotspot rings, and the +-7.5deg arc edges. Overlays SOURCE vs REBUILD so the
notch-top / bore-top transition near r72.9, z7.98 (the 2.08mm residual) is visible. The notch is a
CUT, so the section shows where each profile's inner wall sits.
Run: PYTHONUTF8=1 python -u spike/section_notchvert.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
ANGLES = [0.0, 5.0, 7.5]                                # notch center, hotspot ring, arc edge


def load(path):
    m = trimesh.load(os.path.join(HERE, path), force="mesh")
    m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]])
    return m


def section_rz(m, ang_deg):
    ph = np.radians(ang_deg)
    normal = np.array([-np.sin(ph), np.cos(ph), 0.0])
    segs = trimesh.intersections.mesh_plane(m, plane_normal=normal, plane_origin=[0, 0, 0])
    rad = np.array([np.cos(ph), np.sin(ph), 0.0])
    out = []
    for s in segs:
        rs = s @ rad; zs = s[:, 2]
        if (rs > 0).all() and (rs < 90).all():
            out.append((rs, zs))
    return out


fig, axes = plt.subplots(1, len(ANGLES), figsize=(5 * len(ANGLES), 6), sharey=True)
meshes = [("source_flange.stl", "#d9822b", "SOURCE"),
          ("outputs_flange/assembly.stl", "#2b7fd9", "REBUILD")]
loaded = [(load(p), c, l) for p, c, l in meshes]
for ax, ang in zip(axes, ANGLES):
    for m, col, lab in loaded:
        first = True
        for rs, zs in section_rz(m, ang):
            if rs.min() < 78:
                ax.plot(rs, zs, color=col, lw=1.3, label=(lab if first else None)); first = False
    ax.set_xlim(70, 78); ax.set_ylim(5, 9)
    ax.axvline(72, color="#bbb", ls=":", lw=.6); ax.axvline(75, color="#bbb", ls=":", lw=.6)
    ax.axhline(7.98, color="#e44", ls=":", lw=.6)       # hotspot z
    ax.set_xlabel("radius (mm)"); ax.set_title(f"notch @ {ang}deg")
    ax.grid(alpha=.3)
axes[0].set_ylabel("z (mm, base=0)"); axes[0].legend()
fig.suptitle("FLANGE notch vertical sections (top region) — source vs rebuild")
plt.tight_layout(); plt.savefig(os.path.join(HERE, "section_notchvert.png"), dpi=130)
print("wrote spike/section_notchvert.png")
