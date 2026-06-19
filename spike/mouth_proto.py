"""Mouth prototype — filled-PLUG envelope for the flared collar. The mouth is an open trough (not a
closed double-wall), so model it as a SOLID flared plug (loft filled plugs z0->z14), then shell 2mm,
fuse to the body, cut notches, add lip. The filled plug at z = angular max-radius envelope from a low
center: fills the saddle dip, the clip notches, and the open top into one star-shaped closed outline
(the ears come for free as the tall side maxima). Overlay vs the raw section to verify.

Run: PYTHONUTF8=1 python -u spike/mouth_proto.py
"""
import os, sys, numpy as np, trimesh
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
m = trimesh.load(os.path.join(HERE, "source_intake.stl"), force="mesh")
m.apply_translation([-(m.bounds[:, 0].mean()), -(m.bounds[:, 1].mean()), -m.bounds[0, 2]])
H = float(m.bounds[1, 2] - m.bounds[0, 2])


def section_all(z):
    ss = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if ss is None: return None
    return np.vstack([ss.vertices[e.points][:, :2] for e in ss.entities])


def filled_plug(z, nbin=180, cy=-60.0):
    """Star-shaped outer envelope: from a low center (cy), keep the farthest point per angle bin.
    Fills dip/notches/open-top -> one closed outline. Symmetrize about x=0 (catalog: clean mirror)."""
    P = section_all(z)
    c = np.array([0.0, cy])
    d = P - c; ang = np.arctan2(d[:, 1], d[:, 0]); rad = np.hypot(d[:, 0], d[:, 1])
    bins = np.linspace(-np.pi, np.pi, nbin + 1)
    idx = np.digitize(ang, bins) - 1
    env = []
    for b in range(nbin):
        sel = idx == b
        if sel.sum() == 0: continue
        j = np.where(sel)[0][np.argmax(rad[sel])]
        env.append(P[j])
    env = np.array(env)
    # sort by angle around c for a clean ring
    a2 = np.arctan2(env[:, 1] - cy, env[:, 0]); env = env[np.argsort(a2)]
    return env


fig, ax = plt.subplots(2, 3, figsize=(15, 9))
for k, z in enumerate([0.5, 4, 8, 12, 14, 16]):
    a = ax[k // 3][k % 3]
    P = section_all(z)
    a.plot(P[:, 0], P[:, 1], "0.7", lw=0.5, marker=".", ms=1, ls="none")
    env = filled_plug(z)
    a.plot(np.r_[env[:, 0], env[0, 0]], np.r_[env[:, 1], env[0, 1]], "r-", lw=1.4)
    bx = env[:, 0].max() - env[:, 0].min(); by = env[:, 1].max() - env[:, 1].min()
    a.set_title(f"z={z}  plug bbox {bx:.1f}x{by:.1f}")
    a.set_aspect("equal"); a.grid(alpha=0.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, "mouth_proto.png"), dpi=100)
print("wrote spike/mouth_proto.png")
