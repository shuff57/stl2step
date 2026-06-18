"""Cut the flange in half through the bore (a plane on the Z axis at ANG deg, chosen to miss the
notches @0/90/180/270 and the corner holes @45) and trace the true inner bore+groove section profile
(r vs z), SOURCE vs REBUILD. The sawn outline beats a sampled envelope for the groove shape.
Run: PYTHONUTF8=1 python -u spike/section_groove.py"""
import os, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
ANG = 22.5                                              # off the notches (0/90/..) and corner holes (45)


def load(path):
    m = trimesh.load(os.path.join(HERE, path), force="mesh")
    m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]])
    return m


def section_rz(m, ang_deg):
    ph = np.radians(ang_deg)
    normal = np.array([-np.sin(ph), np.cos(ph), 0.0])      # plane contains Z and the radial @ang
    segs = trimesh.intersections.mesh_plane(m, plane_normal=normal, plane_origin=[0, 0, 0])
    rad = np.array([np.cos(ph), np.sin(ph), 0.0])
    out = []
    for s in segs:
        rs = s @ rad; zs = s[:, 2]
        if (rs > 0).all() and (rs < 90).all():             # the +side, inner region (skip far plate edge)
            out.append((rs, zs))
    return out


fig, ax = plt.subplots(figsize=(7, 7))
for path, col, lab in [("source_flange.stl", "#d9822b", "SOURCE"),
                       ("outputs_flange/assembly.stl", "#2b7fd9", "REBUILD")]:
    m = load(path)
    first = True
    for rs, zs in section_rz(m, ANG):
        if rs.min() < 78:                                  # bore/groove wall (not the outer plate)
            ax.plot(rs, zs, color=col, lw=1.3, label=(lab if first else None)); first = False
ax.set_xlim(70, 78); ax.set_ylim(0, 9)
ax.axvline(72, color="#bbb", ls=":", lw=.6); ax.axvline(74.5, color="#bbb", ls=":", lw=.6)
ax.set_xlabel("radius (mm)"); ax.set_ylabel("z (mm, base=0)")
ax.set_title(f"FLANGE bore+groove SECTION @ {ANG}deg (sawn outline) — source vs rebuild")
ax.legend(); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, "section_groove.png"), dpi=130)
print("wrote spike/section_groove.png")
