"""TWISTLOCK ENGINEERING DRAWING SET — multi-page, fully dimensioned, title-block style
(matches the user's image.png example). ALL GEOMETRY DEPICTS THE SOURCE SCAN MESHES
(source_bezel.stl / source_flange.stl): ortho views are silhouette + sharp-edge line
projections of the source mesh, sections are real trimesh cuts of the source, isometrics
are shaded renders of the source. Dimensions are the measured nominal values (the source
spec) — so the embossed text, tab, true rim curvature etc. all appear as the real target.

Pages:
  1  ASSEMBLY / cover  — assembled + exploded isometric, BOM, parity & provenance, gen. notes
  2  BEZEL  sheet 1/2  — top / front / section A-A / isometric, full dimensions
  3  BEZEL  sheet 2/2  — thread spec + enlarged DETAILS (thread, rim, lip/bore) + param table
  4  FLANGE sheet 1/2  — top / front / right-side / isometric, full dimensions
  5  FLANGE sheet 2/2  — enlarged DETAILS (hole/c'bore, groove, fillet) + param table

Pure matplotlib + trimesh (no new deps).
Run:    PYTHONUTF8=1 python spike/sketch_render.py
Writes: spike/twistlock_drawings.pdf  +  spike/sheet{1..5}_*.png
"""
import os, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import (Polygon as MplPolygon, Rectangle, Circle,
                                FancyBboxPatch, Arc)
from matplotlib.collections import LineCollection
from matplotlib.backends.backend_pdf import PdfPages
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import trimesh

SRC = {"bezel": "source_bezel.stl", "flange": "source_flange.stl", "duct": "source_intake.stl"}

HERE = os.path.dirname(os.path.abspath(__file__))
INK = "#13314f"      # drafting ink
RED = "#a72f2f"      # reference / thread
GREY = "#8a8a8a"
DIA = "⌀"        # ⌀
PM = "±"         # ±
DEG = "°"        # °
DENSITY = 1.04       # g/cm^3, ABS estimate

DIM = dict(arrowstyle="<|-|>", color=INK, lw=0.7, mutation_scale=7, shrinkA=0, shrinkB=0)
LEAD = dict(arrowstyle="-|>", color=INK, lw=0.6, mutation_scale=7)


# ====================================================================== dims
def hdim(ax, x0, x1, y, text, ext_from=None, fs=6.5):
    ax.annotate("", (x0, y), (x1, y), arrowprops=DIM)
    if ext_from is not None:
        for x in (x0, x1):
            ax.plot([x, x], [ext_from, y], color=INK, lw=0.4)
    ax.text((x0 + x1) / 2, y + abs(x1-x0)*0.0 + 1.0, text, ha="center", va="bottom",
            fontsize=fs, color=INK)


def vdim(ax, y0, y1, x, text, ext_from=None, fs=6.5):
    ax.annotate("", (x, y0), (x, y1), arrowprops=DIM)
    if ext_from is not None:
        for y in (y0, y1):
            ax.plot([ext_from, x], [y, y], color=INK, lw=0.4)
    ax.text(x + 1.0, (y0 + y1) / 2, text, ha="left", va="center",
            rotation=90, fontsize=fs, color=INK)


def ddim(ax, d, ang, text, fs=6.5):
    a = math.radians(ang); r = d / 2
    x0, y0, x1, y1 = -r*math.cos(a), -r*math.sin(a), r*math.cos(a), r*math.sin(a)
    ax.annotate("", (x0, y0), (x1, y1), arrowprops=DIM)
    ax.text(x1 + 2.2*math.cos(a), y1 + 2.2*math.sin(a), text, fontsize=fs,
            color=INK, ha="left" if math.cos(a) >= -0.2 else "right", va="center")


def rdim(ax, cx, cy, r, ang, text, fs=6.5):
    a = math.radians(ang)
    x, y = cx + r*math.cos(a), cy + r*math.sin(a)
    ax.annotate("", (cx, cy), (x, y), arrowprops=LEAD)
    ax.text(x + 1.5*math.cos(a), y + 1.5*math.sin(a), text, fontsize=fs, color=INK,
            ha="left" if math.cos(a) >= 0 else "right", va="center")


def leader(ax, x, y, tx, ty, text, fs=6.3, color=INK):
    ax.annotate("", (x, y), (tx, ty),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=0.6, mutation_scale=7))
    ax.text(tx, ty + 0.8, text, fontsize=fs, color=color, ha="left", va="bottom")


def centerlines(ax):
    ax.axhline(0, color=GREY, lw=0.5, ls=(0, (9, 3, 1, 3)))
    ax.axvline(0, color=GREY, lw=0.5, ls=(0, (9, 3, 1, 3)))


def section_line(ax, x, y0, y1, label="A"):
    """Vertical cutting-plane line with end arrows + labels (for the parent view)."""
    ax.plot([x, x], [y0, y1], color=RED, lw=1.0, ls=(0, (12, 3, 2, 3)))
    for y, dy in ((y0, -1), (y1, 1)):
        ax.annotate("", (x, y + dy*9), (x, y), arrowprops=dict(
            arrowstyle="-|>", color=RED, lw=1.0, mutation_scale=10))
        ax.text(x + 3, y + dy*9, label, color=RED, fontsize=8, fontweight="bold",
                ha="left", va="center")


def hsection_line(ax, y, x0, x1, label="A"):
    """Horizontal cutting-plane line with end arrows + labels (parent view)."""
    ax.plot([x0, x1], [y, y], color=RED, lw=1.0, ls=(0, (12, 3, 2, 3)))
    for x, dx in ((x0, -1), (x1, 1)):
        ax.annotate("", (x + dx*9, y), (x, y), arrowprops=dict(
            arrowstyle="-|>", color=RED, lw=1.0, mutation_scale=10))
        ax.text(x + dx*9, y + 3, label, color=RED, fontsize=8, fontweight="bold",
                ha="center", va="bottom")


def detail_bubble(ax, cx, cy, r, label):
    ax.add_patch(Circle((cx, cy), r, fill=False, ec=RED, lw=0.9, ls=(0, (5, 3))))
    ax.text(cx, cy + r + 1.5, label, color=RED, fontsize=8, fontweight="bold", ha="center")


def datum(ax, x, y, tx, ty, label):
    ax.annotate("", (x, y), (tx, ty), arrowprops=dict(arrowstyle="-", color=INK, lw=0.6))
    ax.add_patch(Rectangle((tx-2.2, ty-2.2), 4.4, 4.4, fill=False, ec=INK, lw=0.9))
    ax.text(tx, ty, label, fontsize=7, fontweight="bold", color=INK, ha="center", va="center")
    ax.add_patch(MplPolygon([(x, y), (x-1.6, y-3), (x+1.6, y-3)], closed=True,
                            facecolor=INK, edgecolor=INK))


# ================================================================== 3D render
def _load(path):
    m = trimesh.load(path)
    return m.dump(concatenate=True) if isinstance(m, trimesh.Scene) else m


def render_meshes(ax, specs, elev=24, azim=-58, light=(0.45, 0.55, 1.0)):
    """specs = [(stl_path_or_mesh, base_rgb, dz), ...]. Combined-extent shaded render."""
    L = np.array(light) / np.linalg.norm(light)
    allv = []
    for src, base, dz in specs:
        m = _load(src) if isinstance(src, str) else src
        v = m.vertices.copy(); v[:, 2] += dz
        # two-sided lighting: scan meshes have inconsistent normals, so |n.L| (not clipped)
        # avoids black back-faces; high ambient floor keeps the whole part legible.
        shade = 0.55 + 0.45 * np.abs(m.face_normals @ L)
        colors = np.array(base)[None, :] * shade[:, None]
        ax.add_collection3d(Poly3DCollection(v[m.faces], facecolors=colors, edgecolors="none"))
        allv.append(v)
    V = np.vstack(allv)
    ax.set_xlim(V[:, 0].min(), V[:, 0].max())
    ax.set_ylim(V[:, 1].min(), V[:, 1].max())
    ax.set_zlim(V[:, 2].min(), V[:, 2].max())
    ax.set_box_aspect(np.ptp(V, axis=0))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()


# ============================================ SOURCE-mesh views (depict scan)
# All views depict the SOURCE scan mesh, not the rebuild. Ortho views = silhouette +
# sharp-edge line projection; sections = real trimesh planar cuts. Centred so the part's
# XY centre is the origin and its base sits at z=0 (matches the sheet dimensions).
_DROP = {"top": 2, "front": 1, "side": 0}            # world axis dropped per view
_VDIR = {"top": np.array([0, 0, 1.]), "front": np.array([0, 1, 0.]), "side": np.array([1, 0, 0.])}
_src_cache = {}


def source_mesh(part):
    """Cached, centred source scan mesh for 'bezel' or 'flange'."""
    if part not in _src_cache:
        m = trimesh.load(os.path.join(HERE, SRC[part]))
        if isinstance(m, trimesh.Scene):
            m = m.dump(concatenate=True)
        c = m.bounds.mean(axis=0)
        m.apply_translation([-c[0], -c[1], -m.bounds[0][2]])    # XY centred, base z=0
        _src_cache[part] = m
    return _src_cache[part]


def mesh_lines(mesh, view, sharp_deg=35):
    """2D line segments (silhouette + sharp creases) of the mesh for an ortho view."""
    keep = [a for a in (0, 1, 2) if a != _DROP[view]]
    fa = mesh.face_adjacency
    d = mesh.face_normals @ _VDIR[view]
    sil = (d[fa[:, 0]] * d[fa[:, 1]]) < 0                       # silhouette edges
    sharp = mesh.face_adjacency_angles > np.radians(sharp_deg)  # crease edges
    return mesh.vertices[mesh.face_adjacency_edges[sil | sharp]][:, :, keep]   # (m,2,2)


def mesh_section(mesh, normal, view):
    """Closed cut-profile polygons from a real planar section of the source mesh."""
    keep = [a for a in (0, 1, 2) if a != _DROP[view]]
    sec = mesh.section(plane_origin=[0, 0, 0], plane_normal=normal)
    if sec is None:
        return []
    return [sec.vertices[e.points][:, keep] for e in sec.entities]


def draw_lines(ax, segs, color=INK, lw=0.5):
    if len(segs):
        ax.add_collection(LineCollection(list(segs), colors=color, linewidths=lw))


# ==================================================================== tables
def table(bg, x, y, col_w, rows, fs=7.8, rh=0.025, header=True):
    """Simple grid table in axes-fraction coords on the background axes."""
    w = sum(col_w); n = len(rows)
    top = y; bottom = y - n*rh
    bg.add_patch(Rectangle((x, bottom), w, n*rh, fill=False, ec=INK, lw=0.9))
    for i in range(1, n):
        yy = top - i*rh
        bg.plot([x, x+w], [yy, yy], color=INK, lw=0.4)
    cx = x
    for j, cw in enumerate(col_w[:-1]):
        cx += cw
        bg.plot([cx, cx], [bottom, top], color=INK, lw=0.4)
    for i, row in enumerate(rows):
        cx = x
        for j, cell in enumerate(row):
            wt = "bold" if (header and i == 0) else "normal"
            bg.text(cx + 0.004, top - i*rh - rh*0.68, str(cell), fontsize=fs,
                    color=INK, fontweight=wt, va="center")
            cx += col_w[j]
    return bottom


def proj_symbol(bg, x, y, s=0.018):
    """Third-angle projection symbol (frustum: circles + trapezoid, side to right)."""
    bg.add_patch(Circle((x, y), s, fill=False, ec=INK, lw=0.7))
    bg.add_patch(Circle((x, y), s*0.55, fill=False, ec=INK, lw=0.7))
    tx = x + s*2.4
    bg.add_patch(MplPolygon([(tx-s*1.2, y-s), (tx+s*1.2, y-s*0.55),
                             (tx+s*1.2, y+s*0.55), (tx-s*1.2, y+s)],
                            closed=True, fill=False, ec=INK, lw=0.7))
    bg.plot([x-s*1.5, tx+s*1.6], [y, y], color=GREY, lw=0.4, ls=(0, (6, 2, 1, 2)))


# ============================================================== sheet frame
def frame(fig, title, sub, sheet_no, sheet_tot, scale, notes, material, mass_g):
    bg = fig.add_axes([0, 0, 1, 1]); bg.set_xlim(0, 1); bg.set_ylim(0, 1); bg.set_axis_off()
    bg.add_patch(Rectangle((0.012, 0.016), 0.976, 0.968, fill=False, ec=INK, lw=1.7))
    bg.add_patch(Rectangle((0.020, 0.024), 0.960, 0.952, fill=False, ec=INK, lw=0.6))
    # ---- title block (bottom-right)
    tx, ty, tw, th = 0.60, 0.030, 0.378, 0.150
    bg.add_patch(Rectangle((tx, ty), tw, th, fill=False, ec=INK, lw=1.1))
    bg.plot([tx, tx+tw], [ty+th*0.66, ty+th*0.66], color=INK, lw=0.5)
    bg.plot([tx, tx+tw], [ty+th*0.33, ty+th*0.33], color=INK, lw=0.5)
    bg.plot([tx+tw*0.46, tx+tw*0.46], [ty, ty+th*0.66], color=INK, lw=0.5)
    bg.plot([tx+tw*0.74, tx+tw*0.74], [ty, ty+th*0.33], color=INK, lw=0.5)
    bg.text(tx+0.008, ty+th*0.84, title, fontsize=11, fontweight="bold", color=INK)
    bg.text(tx+0.008, ty+th*0.71, sub, fontsize=6.4, color=GREY)
    bg.text(tx+0.008, ty+th*0.52, f"Material:  {material}", fontsize=6.4, color=INK)
    bg.text(tx+0.008, ty+th*0.40, f"Mass (est):  {mass_g:.0f} g  @ {DENSITY} g/cm{chr(179)}",
            fontsize=6.4, color=INK)
    bg.text(tx+0.008, ty+th*0.22, "Finish:  as-molded", fontsize=6.4, color=INK)
    bg.text(tx+0.008, ty+th*0.09, "Tol (ISO 2768-1 m)", fontsize=6.4, color=INK)
    bg.text(tx+tw*0.48, ty+th*0.52, "reSHape parametric rebuild", fontsize=6.2, color=INK)
    bg.text(tx+tw*0.48, ty+th*0.40, "Drawn: Claude   2026-06-17", fontsize=6.2, color=INK)
    bg.text(tx+tw*0.48, ty+th*0.22, f"Scale  {scale}", fontsize=6.2, color=INK)
    bg.text(tx+tw*0.76, ty+th*0.22, f"Sheet {sheet_no}/{sheet_tot}", fontsize=6.2, color=INK)
    bg.text(tx+tw*0.48, ty+th*0.09, "Proj:", fontsize=6.2, color=INK)
    proj_symbol(bg, tx+tw*0.66, ty+th*0.115)
    # ---- notes (bottom-left)
    nx, ny = 0.028, 0.165
    bg.text(nx, ny, "NOTES, UNLESS OTHERWISE SPECIFIED", fontsize=7.2,
            fontweight="bold", color=INK)
    for i, line in enumerate(notes):
        bg.text(nx, ny - 0.020*(i+1), f"{i+1}.  {line}", fontsize=6.2, color=INK)
    return bg


# ====================================================== BEZEL geometry consts
B = dict(BORE=64.0, ROOT=65.5, LIP=66.0, CREST=71.5, RIM=74.5, RIMB=71.5,
         H=56.9, RIM_Z=17.0, WALL=53.0, Z0=19.0, Z1=53.0, PITCH=11.8,
         # bayonet tab (4x @ 90deg): triangular radial ramp, apex peak r at z=TAB_ZAP
         TAB_PEAK=74.6, TAB_IN=70.0, TAB_Z0=3.5, TAB_ZAP=6.0, TAB_Z1=8.0, TAB_LEN=8.0)


# ===================================================================== PAGE 1
def page_assembly(pdf, masses):
    fig = plt.figure(figsize=(16, 10))
    bg = frame(fig, "TWISTLOCK ASSEMBLY", "alarm.com twist-lock mount — reverse-engineered",
               1, 5, "1:2.5",
               ["ALL DIMENSIONS IN MILLIMETRES.  THIRD-ANGLE PROJECTION.",
                "ISOMETRICS + VIEWS DEPICT THE SOURCE SCAN MESHES (source_*.stl).",
                "DIMENSIONS ARE MEASURED NOMINALS; REBUILD IS FULLY PARAMETRIC (no freeform).",
                "PARITY GATED BY BIDIRECTIONAL HAUSDORFF, REBUILD VS SOURCE (see table).",
                "MASS ESTIMATES ASSUME ABS @ 1.04 g/cm3; ADJUST FOR ACTUAL RESIN."],
               material="ASSEMBLY", mass_g=masses["bezel"]+masses["flange"])
    fig.text(0.5, 0.955, "TWISTLOCK ASSEMBLY — DRAWING SET COVER (SOURCE SCAN)", ha="center",
             fontsize=13, fontweight="bold", color=INK)
    src_f = source_mesh("flange"); src_b = source_mesh("bezel")

    # assembled isometric (source scan, bezel seated on flange)
    ax = fig.add_axes([0.04, 0.40, 0.44, 0.50], projection="3d")
    render_meshes(ax, [(src_f, (0.72, 0.78, 0.86), 0.0), (src_b, (0.58, 0.68, 0.84), F["T"])])
    fig.text(0.26, 0.90, "ASSEMBLED — SOURCE (ISO)", ha="center", fontsize=8, fontweight="bold", color=INK)

    # exploded isometric (source scan)
    ax = fig.add_axes([0.50, 0.40, 0.44, 0.50], projection="3d")
    render_meshes(ax, [(src_f, (0.72, 0.78, 0.86), 0.0), (src_b, (0.58, 0.68, 0.84), 80.0)])
    fig.text(0.72, 0.90, "EXPLODED — SOURCE (ISO)", ha="center", fontsize=8, fontweight="bold", color=INK)

    # BOM
    fig.text(0.045, 0.36, "BILL OF MATERIALS", fontsize=8, fontweight="bold", color=INK)
    table(bg, 0.045, 0.345, [0.035, 0.135, 0.10, 0.10, 0.075],
          [["#", "PART", "FILE", "ENVELOPE", "MASS"],
           ["1", "Bezel (ring)", "bezel.py", f"{DIA}149 x 56.9", f"{masses['bezel']:.0f} g"],
           ["2", "Flange (plate)", "flange.py", "158.98 sq x 8.68", f"{masses['flange']:.0f} g"]])

    # parity / provenance
    fig.text(0.50, 0.36, "PARITY vs SOURCE (Hausdorff, % of bbox diag)", fontsize=8,
             fontweight="bold", color=INK)
    table(bg, 0.50, 0.345, [0.10, 0.07, 0.07, 0.12, 0.085],
          [["PART", "rms", "p95", "bbox match", "STATUS"],
           ["Bezel", "0.56%", "1.48%", "148.97/149.07", "WATERTIGHT"],
           ["Flange", "0.10%", "0.24%", "exact", "~1:1"]])
    fig.text(0.50, 0.235,
             "Residual error (heatmap): rim curvature > thread runout/fade > embossed text > tab\n"
             "Flange residual: bore groove profile + 4 unmodeled bore notches.",
             fontsize=6.4, color=GREY)
    pdf.savefig(fig); fig.savefig(os.path.join(HERE, "sheet1_assembly.png"), dpi=140)
    plt.close(fig); print("page 1 (assembly) done")


# ===================================================================== PAGE 2
def page_bezel_views(pdf, mass):
    b = B; RIM = b["RIM"]; H = b["H"]
    fig = plt.figure(figsize=(16, 10))
    frame(fig, "BEZEL", "twistlock part 1 of 2 — threaded ring (body of revolution, Z axis)",
          2, 5, "1:1",
          ["ALL DIMENSIONS IN MM.  THIRD-ANGLE PROJECTION.",
           "VIEWS DEPICT THE SOURCE SCAN (source_bezel.stl); dims are measured nominals.",
           "BODY OF REVOLUTION ABOUT DATUM AXIS A (Z).  THREAD: LEFT-HAND, PITCH 11.8.",
           "DIA TOLERANCE " + PM + "0.20; LENGTHS PER ISO 2768-1 m.",
           "SOURCE FEATURES VISIBLE: embossed 'alarm.com' text, bottom tab, true rim curve."],
          material="ABS/PC (est.)", mass_g=mass)
    mesh = source_mesh("bezel")

    # TOP VIEW (upper-left) — SOURCE scan, silhouette + crease lines
    ax = fig.add_axes([0.045, 0.55, 0.30, 0.38]); ax.set_aspect("equal"); ax.axis("off")
    centerlines(ax)
    draw_lines(ax, mesh_lines(mesh, "top"), lw=0.4)
    ddim(ax, 2*RIM, 90, f"{DIA}149.0")
    ddim(ax, 2*b["BORE"], -42, f"{DIA}128")
    leader(ax, b["TAB_PEAK"]*math.cos(0), b["TAB_PEAK"]*math.sin(0),         # tab at 0deg (+X)
           RIM+18, RIM*0.20, f"4x BAYONET TAB @ 90{DEG}", color=INK)
    leader(ax, b["CREST"]*math.cos(math.radians(150)), b["CREST"]*math.sin(math.radians(150)),
           -RIM-16, RIM*0.5, f"crest {DIA}143", color=RED)
    hsection_line(ax, 0, -RIM-6, RIM+6, "A")
    ax.text(0, -RIM-16, "TOP VIEW", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-RIM-26, RIM+26); ax.set_ylim(-RIM-22, RIM+16)

    # FRONT VIEW (lower-left, aligned under top) — SOURCE scan (true helix + text + tab)
    ax = fig.add_axes([0.045, 0.20, 0.30, 0.30]); ax.set_aspect("equal"); ax.axis("off")
    draw_lines(ax, mesh_lines(mesh, "front"), lw=0.4)
    datum(ax, 0, 0, -RIM-12, -6, "A")
    vdim(ax, 0, H, RIM+8, "56.9", ext_from=RIM)
    hdim(ax, -RIM, RIM, -10, f"{DIA}149", ext_from=0)
    ax.text(0, -18, "FRONT VIEW  (thread LH)", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-RIM-26, RIM+24); ax.set_ylim(-22, H+10)

    # SECTION A-A (right of front) — REAL planar cut of the source mesh (y=0)
    ax = fig.add_axes([0.40, 0.20, 0.22, 0.32]); ax.set_aspect("equal"); ax.axis("off")
    for poly in mesh_section(mesh, [0, 1, 0], "front"):
        ax.add_patch(MplPolygon(poly, closed=True, fill=False, hatch="////", edgecolor=INK, lw=0.7))
    ax.axvline(0, color=GREY, lw=0.5, ls=(0, (9, 3, 1, 3)))
    vdim(ax, 0, H, RIM+10, "56.9", ext_from=RIM)
    hdim(ax, -b["BORE"], b["BORE"], -8, f"{DIA}128", ext_from=0)
    detail_bubble(ax, b["CREST"], 36, 8, "B")     # thread detail ref -> sheet 3
    detail_bubble(ax, RIM, b["RIM_Z"], 7, "C")    # rim detail ref -> sheet 3
    detail_bubble(ax, b["TAB_PEAK"], b["TAB_ZAP"], 6, "D")   # tab (in this y=0 cut) -> sheet 3
    ax.text(0, H+8, "SECTION A-A  (source cut, y=0)", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-RIM-30, RIM+34); ax.set_ylim(-18, H+14)

    # ISOMETRIC (upper-right) — shaded SOURCE scan
    ax3 = fig.add_axes([0.63, 0.46, 0.35, 0.48], projection="3d")
    render_meshes(ax3, [(os.path.join(HERE, SRC["bezel"]), (0.58, 0.68, 0.84), 0.0)])
    fig.text(0.80, 0.93, "ISOMETRIC — SOURCE SCAN", ha="center", fontsize=8, fontweight="bold", color=INK)
    fig.text(0.80, 0.21, "RIGHT-SIDE VIEW identical (axisymmetric)", ha="center",
             fontsize=6.5, color=GREY, style="italic")
    pdf.savefig(fig); fig.savefig(os.path.join(HERE, "sheet2_bezel_views.png"), dpi=140)
    plt.close(fig); print("page 2 (bezel views) done")


# ===================================================================== PAGE 3
def page_bezel_detail(pdf, mass):
    b = B
    fig = plt.figure(figsize=(16, 10))
    bg = frame(fig, "BEZEL — DETAILS", "twistlock part 1 — thread form & profile details",
               3, 5, "AS NOTED",
               ["ALL DIMENSIONS IN MM.  ENLARGED DETAILS — SCALES AS NOTED.",
                "THREAD FORM IS A GENERIC TRAPEZOID (bd_warehouse Thread), NOT ISO METRIC.",
                "RADIAL DEPTH = CREST r71.5 - ROOT r65.5 = 6.0 mm.",
                "RIB AXIAL ZONE z19..53 (34 mm, ~2.9 TURNS AT PITCH 11.8)."],
               material="ABS/PC (est.)", mass_g=mass)

    # DETAIL B — thread profile (scale 4:1)
    ax = fig.add_axes([0.05, 0.45, 0.40, 0.45]); ax.set_aspect("equal"); ax.axis("off")
    root, crest, pitch = 0.0, 6.0, 11.8       # radial: 0=root(r65.5), 6=crest(r71.5)
    for k in range(3):
        zc = k*pitch
        tooth = [(root, zc-3.0), (crest, zc-1.0), (crest, zc+1.0), (root, zc+3.0)]
        ax.add_patch(MplPolygon(tooth, closed=True, facecolor="#f0d7d7", edgecolor=RED, lw=1.2))
    ax.plot([root, root], [-4, 2*pitch+4], color=INK, lw=1.3)        # root line
    ax.plot([crest, crest], [-4, 2*pitch+4], color=GREY, lw=0.6, ls=(0, (5, 3)))
    vdim(ax, -1+pitch, 1+pitch, crest+2.2, "apex 2.0", ext_from=crest)
    vdim(ax, -3+pitch, 3+pitch, crest+5.5, "root w 6.0", ext_from=crest)
    vdim(ax, pitch*0.5-3+ -0+ -0, pitch*1.5-3, root-2.5, "P 11.8", ext_from=root)
    hdim(ax, root, crest, -6, "depth 6.0", ext_from=None)
    ax.text(crest/2, 2*pitch+7, "DETAIL B — THREAD FORM  (4:1)", ha="center",
            fontsize=8, fontweight="bold", color=INK)
    ax.text(crest/2, -10, "crest = " + DIA + "143 (r71.5)   root = " + DIA + "131 (r65.5)   LEFT-hand",
            ha="center", fontsize=6.6, color=INK)
    ax.set_xlim(-9, crest+10); ax.set_ylim(-13, 2*pitch+10)

    # DETAIL C — rim profile (scale 2:1)
    ax = fig.add_axes([0.50, 0.50, 0.30, 0.40]); ax.set_aspect("equal"); ax.axis("off")
    rim = [(b["RIMB"], 0), (b["RIM"], b["RIM_Z"]), (b["ROOT"], b["RIM_Z"]), (b["ROOT"], b["RIM_Z"]-12)]
    ax.add_patch(MplPolygon(rim + [(b["RIMB"], 0)], closed=True, fill=False, hatch="////",
                            edgecolor=INK, lw=1.3))
    hdim(ax, b["RIMB"], b["RIM"], b["RIM_Z"]+3, "flare +3.0 (71.5->74.5)", ext_from=b["RIM_Z"])
    vdim(ax, 0, b["RIM_Z"], b["RIM"]+3, "17.0", ext_from=b["RIM"])
    ax.text((b["RIMB"]+b["RIM"])/2, b["RIM_Z"]+9, "DETAIL C — RIM  (2:1)",
            ha="center", fontsize=8, fontweight="bold", color=INK)
    ax.text((b["RIMB"]+b["RIM"])/2, -6,
            "NOTE: source rim is gently CURVED; rebuild uses a straight cone flare (residual ~2-3mm).",
            ha="center", fontsize=6.3, color=RED)
    ax.set_xlim(b["ROOT"]-4, b["RIM"]+22); ax.set_ylim(-9, b["RIM_Z"]+13)

    # DETAIL D — bayonet tab (scale 4:1): triangular radial ramp in the (r,z) plane
    ax = fig.add_axes([0.80, 0.50, 0.18, 0.40]); ax.set_aspect("equal"); ax.axis("off")
    tp, tin = b["TAB_PEAK"], b["TAB_IN"]; tz0, tza, tz1 = b["TAB_Z0"], b["TAB_ZAP"], b["TAB_Z1"]
    rim_r = lambda z: b["RIMB"] + (b["RIM"] - b["RIMB"]) * z / b["RIM_Z"]    # cone flare baseline
    ax.plot([rim_r(tz0 - 1.5), rim_r(tz1 + 2)], [tz0 - 1.5, tz1 + 2],        # rim surface (dashed)
            color=GREY, lw=0.8, ls=(0, (5, 3)))
    ax.add_patch(MplPolygon([(tin, tz0), (tp, tza), (tin, tz1)], closed=True,
                            facecolor="#d9e6f2", edgecolor=INK, lw=1.3))
    hdim(ax, rim_r(tza), tp, tza, "+2.0", ext_from=None)                     # radial protrusion
    vdim(ax, tz0, tz1, tp + 2.4, "z3.5-8.0", ext_from=tp)                    # axial extent (4.5)
    ax.plot([tp, tp + 3.5], [tza, tza], color=INK, lw=0.4)                   # apex leader
    ax.text(tp + 3.8, tza, f"apex {DIA}149.2\n(r74.6) @ z6.0", va="center", fontsize=6.2, color=INK)
    ax.text((tin + tp) / 2, tz1 + 2.4, "DETAIL D — BAYONET TAB  (4:1)", ha="center",
            fontsize=8, fontweight="bold", color=INK)
    ax.text((tin + tp) / 2, tz0 - 2.6,
            f"triangular ramp, apex z6.0\n4 PLACES @ 90{DEG}   tangential L 8.0",
            ha="center", fontsize=6.3, color=INK)
    ax.set_xlim(tin - 3, tp + 17); ax.set_ylim(tz0 - 6, tz1 + 7)

    # thread spec block + param table (bottom)
    fig.text(0.05, 0.40, "THREAD SPECIFICATION", fontsize=8, fontweight="bold", color=INK)
    table(bg, 0.05, 0.385, [0.13, 0.12],
          [["PARAMETER", "VALUE"],
           ["Form", "trapezoid (generic)"],
           ["Major / crest dia", f"{DIA}143.0 (r71.5)"],
           ["Minor / root dia", f"{DIA}131.0 (r65.5)"],
           ["Radial depth", "6.0 mm"],
           ["Pitch / lead", "11.8 / 11.8 (1 start)"],
           ["Hand", "LEFT"],
           ["Crest / root width", "2.0 / 6.0 mm"],
           ["Rib zone (axial)", "z19..53 (34 mm)"],
           ["Helix rate", f"-30.7{DEG}/mm (src) / -30.5 (reb)"]], rh=0.024)

    fig.text(0.42, 0.40, "BODY PARAMETERS", fontsize=8, fontweight="bold", color=INK)
    table(bg, 0.42, 0.385, [0.13, 0.10, 0.11],
          [["FEATURE", "VALUE", "NOTE"],
           ["Bore dia", f"{DIA}128.0", "through, r64"],
           ["Rim dia (bottom/top)", f"{DIA}143 / {DIA}149", "flared cone z0..17"],
           ["Thread wall (root)", f"{DIA}131.0", "r65.5, z17..53"],
           ["Lip dia", f"{DIA}132.0", "r66, z53..56.9"],
           ["Bayonet tab", f"{DIA}149.2 peak", "4x@90, z4-8, L8"],
           ["Overall height", "56.9", "datum A = base"],
           ["Volume / mass", f"112.1 cm{chr(179)} / {mass:.0f} g", f"@ {DENSITY}"]], rh=0.024)
    pdf.savefig(fig); fig.savefig(os.path.join(HERE, "sheet3_bezel_detail.png"), dpi=140)
    plt.close(fig); print("page 3 (bezel detail) done")


# ===================================================== FLANGE geometry consts
F = dict(L=158.98, W=158.99, T=8.68, CR=20.0, BORE=144.0, GROOVE=149.0,
         HOLE=5.08, CB=10.28, CBD=1.7, HX=66.0, HY=66.0)


# ===================================================================== PAGE 4
def page_flange_views(pdf, mass):
    f = F; L = f["L"]; W = f["W"]; T = f["T"]
    fig = plt.figure(figsize=(16, 10))
    frame(fig, "FLANGE", "twistlock part 2 of 2 — square mounting plate",
          4, 5, "1:1.4",
          ["ALL DIMENSIONS IN MM.  THIRD-ANGLE PROJECTION.",
           "VIEWS DEPICT THE SOURCE SCAN (source_flange.stl); dims are measured nominals.",
           "HOLE PATTERN BASIC FROM DATUM B (PLATE CENTRE): " + PM + "66.00.",
           "4x " + DIA + "5.08 THRU, " + DIA + "10.28 C'BORE x 1.7 DEEP FROM TOP.",
           "SOURCE FEATURES VISIBLE: 4 bore notches, bottom text, true groove profile."],
          material="ABS/PC (est.)", mass_g=mass)
    mesh = source_mesh("flange")

    # TOP VIEW (upper-left) — SOURCE scan, silhouette + crease lines
    ax = fig.add_axes([0.045, 0.50, 0.34, 0.42]); ax.set_aspect("equal"); ax.axis("off")
    centerlines(ax)
    draw_lines(ax, mesh_lines(mesh, "top"), lw=0.4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ax.plot([sx*f["HX"]-8, sx*f["HX"]+8], [sy*f["HY"], sy*f["HY"]], color=GREY, lw=0.4)
            ax.plot([sx*f["HX"], sx*f["HX"]], [sy*f["HY"]-8, sy*f["HY"]+8], color=GREY, lw=0.4)
    hdim(ax, -L/2, L/2, -W/2-14, "158.98", ext_from=-W/2)
    vdim(ax, -W/2, W/2, L/2+14, "158.99", ext_from=L/2)
    hdim(ax, 0, f["HX"], W/2+10, "66.00", ext_from=f["HY"])
    vdim(ax, 0, f["HY"], -L/2-10, "66.00", ext_from=-f["HX"])
    ddim(ax, f["BORE"], -90, f"{DIA}144")
    leader(ax, f["GROOVE"]/2*math.cos(math.radians(35)), f["GROOVE"]/2*math.sin(math.radians(35)),
           L/2-4, W/2-2, f"groove {DIA}149 (upper)", color=RED)
    leader(ax, f["HX"]+f["CB"]/2, f["HY"]+f["CB"]/2, f["HX"]+16, f["HY"]+18,
           f"4x {DIA}5.08 THRU\n{DIA}10.28 c'bore x1.7")
    rdim(ax, -L/2+f["CR"], W/2-f["CR"], f["CR"], 135, "R20")
    datum(ax, 0, -W/2, 0, -W/2-22, "B")
    hsection_line(ax, 0, -L/2-6, L/2+6, "D")
    ax.text(0, -W/2-26, "TOP VIEW", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-L/2-28, L/2+32); ax.set_ylim(-W/2-30, W/2+26)

    # SECTION D-D (lower-left) — REAL planar cut of the source mesh (y=0)
    ax = fig.add_axes([0.045, 0.27, 0.34, 0.17]); ax.set_aspect("equal"); ax.axis("off")
    for poly in mesh_section(mesh, [0, 1, 0], "front"):
        ax.add_patch(MplPolygon(poly, closed=True, fill=False, hatch="////", edgecolor=INK, lw=0.6))
    vdim(ax, 0, T, -L/2-8, "8.68", ext_from=-L/2)
    leader(ax, f["GROOVE"]/2, T*0.7, L/2-40, T+5, f"groove {DIA}149 (upper half)", color=RED)
    ax.text(0, -7, "SECTION D-D  (source cut, y=0)", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.text(0, -11.5, "c'bores lie off this plane — see DETAIL E (sheet 5)", ha="center",
            fontsize=5.8, color=GREY, style="italic")
    ax.set_xlim(-L/2-22, L/2+14); ax.set_ylim(-14, T+10)

    # RIGHT SIDE VIEW (right of section) — SOURCE scan
    ax = fig.add_axes([0.40, 0.27, 0.17, 0.17]); ax.set_aspect("equal"); ax.axis("off")
    draw_lines(ax, mesh_lines(mesh, "side"), lw=0.4)
    vdim(ax, 0, T, W/2+6, "8.68", ext_from=W/2)
    hdim(ax, -W/2, W/2, -7, "158.99", ext_from=0)
    ax.text(0, T+5, "RIGHT SIDE VIEW", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-W/2-10, W/2+18); ax.set_ylim(-10, T+9)

    # ISOMETRIC (upper-right) — shaded SOURCE scan
    ax3 = fig.add_axes([0.60, 0.44, 0.38, 0.50], projection="3d")
    render_meshes(ax3, [(os.path.join(HERE, SRC["flange"]), (0.72, 0.78, 0.86), 0.0)])
    fig.text(0.79, 0.93, "ISOMETRIC — SOURCE SCAN", ha="center", fontsize=8, fontweight="bold", color=INK)
    pdf.savefig(fig); fig.savefig(os.path.join(HERE, "sheet4_flange_views.png"), dpi=140)
    plt.close(fig); print("page 4 (flange views) done")


# ===================================================================== PAGE 5
def page_flange_detail(pdf, mass):
    f = F
    fig = plt.figure(figsize=(16, 10))
    bg = frame(fig, "FLANGE — DETAILS", "twistlock part 2 — hole, groove & fillet details",
               5, 5, "AS NOTED",
               ["ALL DIMENSIONS IN MM.  ENLARGED DETAILS — SCALES AS NOTED.",
                "COUNTERBORES ARE FROM THE TOP FACE ONLY.",
                "GROOVE IS A WIDER BORE IN THE UPPER HALF OF THE PLATE THICKNESS.",
                "FILLET R20 ON ALL 4 VERTICAL CORNERS."],
               material="ABS/PC (est.)", mass_g=mass)

    # DETAIL E — corner hole + counterbore (section, 3:1)
    ax = fig.add_axes([0.05, 0.50, 0.26, 0.40]); ax.set_aspect("equal"); ax.axis("off")
    T = f["T"]
    ax.add_patch(Rectangle((-9, 0), 18, T, fill=False, ec=INK, lw=1.0))
    ax.add_patch(Rectangle((-f["HOLE"]/2, -0.3), f["HOLE"], T+0.6, facecolor="white", edgecolor="none"))
    for x in (-f["HOLE"]/2, f["HOLE"]/2):
        ax.plot([x, x], [0, T], color=INK, lw=1.1)
    ax.add_patch(Rectangle((-f["CB"]/2, T-f["CBD"]), f["CB"], f["CBD"]+0.3, facecolor="white", edgecolor="none"))
    for x in (-f["CB"]/2, f["CB"]/2):
        ax.plot([x, x], [T-f["CBD"], T], color=INK, lw=1.1)
    ax.plot([-f["CB"]/2, f["CB"]/2], [T-f["CBD"], T-f["CBD"]], color=INK, lw=1.1)
    hdim(ax, -f["HOLE"]/2, f["HOLE"]/2, -2.5, f"{DIA}5.08", ext_from=0)
    hdim(ax, -f["CB"]/2, f["CB"]/2, T+2.5, f"{DIA}10.28", ext_from=T)
    vdim(ax, T-f["CBD"], T, 9, "1.7", ext_from=f["CB"]/2)
    vdim(ax, 0, T, -11, "8.68", ext_from=-9)
    ax.text(0, T+7, "DETAIL E — HOLE/C'BORE (3:1)", ha="center", fontsize=8, fontweight="bold", color=INK)
    ax.set_xlim(-15, 16); ax.set_ylim(-5, T+10)

    # DETAIL F — bore groove (section, 3:1)
    ax = fig.add_axes([0.37, 0.50, 0.26, 0.40]); ax.set_aspect("equal"); ax.axis("off")
    bx = f["BORE"]/2
    ax.add_patch(Rectangle((bx, 0), 14, T, fill=False, ec=INK, lw=1.0))   # wall to the right of bore
    ax.plot([bx, bx], [0, T/2], color=INK, lw=1.2)                        # lower bore wall r72
    ax.plot([f["GROOVE"]/2, f["GROOVE"]/2], [T/2, T], color=RED, lw=1.2)  # groove wall r74.5
    ax.plot([bx, f["GROOVE"]/2], [T/2, T/2], color=RED, lw=1.0)           # step
    hdim(ax, bx, f["GROOVE"]/2, T+2, f"step {DIA}144->{DIA}149 (2.5 r)", ext_from=T)
    vdim(ax, T/2, T, bx+16, "upper half", ext_from=f["GROOVE"]/2)
    ax.text((bx+f["GROOVE"]/2)/2, -4, "DETAIL F — BORE GROOVE (3:1)", ha="center",
            fontsize=8, fontweight="bold", color=INK)
    ax.text((bx+8), -7, "NOTE: exact groove fillet/profile approximated.", ha="center",
            fontsize=6.2, color=RED)
    ax.set_xlim(bx-4, bx+24); ax.set_ylim(-9, T+8)

    # DETAIL G — corner fillet (2:1)
    ax = fig.add_axes([0.69, 0.50, 0.26, 0.40]); ax.set_aspect("equal"); ax.axis("off")
    L = f["L"]; W = f["W"]; cr = f["CR"]
    cx, cy = -L/2+cr, W/2-cr
    ax.plot([cx, L/2], [W/2, W/2], color=INK, lw=1.3)
    ax.plot([-L/2, -L/2], [-W/2, cy], color=INK, lw=1.3)
    ax.add_patch(Arc((cx, cy), 2*cr, 2*cr, angle=0, theta1=90, theta2=180, color=INK, lw=1.3))
    rdim(ax, cx, cy, cr, 135, "R20.0")
    ax.plot([cx], [cy], marker="+", color=GREY, ms=8)
    ax.text(cx+10, cy-cr-6, "DETAIL G — CORNER FILLET (2:1)", ha="center",
            fontsize=8, fontweight="bold", color=INK)
    ax.set_xlim(-L/2-6, cx+30); ax.set_ylim(cy-cr-12, W/2+6)

    # param table
    fig.text(0.05, 0.40, "FLANGE PARAMETERS", fontsize=8, fontweight="bold", color=INK)
    table(bg, 0.05, 0.385, [0.14, 0.11, 0.16],
          [["FEATURE", "VALUE", "NOTE"],
           ["Plate L x W", "158.98 x 158.99", "square"],
           ["Thickness", "8.68", "datum on bottom face"],
           ["Corner fillet", "R20.0", "4x vertical edges"],
           ["Central bore", f"{DIA}144.0", "r72"],
           ["Bore groove", f"{DIA}149.0", "upper half, r74.5"],
           ["Corner holes", f"4x {DIA}5.08 THRU", "at (" + PM + "66, " + PM + "66)"],
           ["Counterbore", f"{DIA}10.28 x 1.7", "from top"],
           ["Volume / mass", f"70.5 cm{chr(179)} / {mass:.0f} g", f"@ {DENSITY} g/cm{chr(179)}"]], rh=0.024)
    pdf.savefig(fig); fig.savefig(os.path.join(HERE, "sheet5_flange_detail.png"), dpi=140)
    plt.close(fig); print("page 5 (flange detail) done")


# ======================================================================= main
# ====================================================== DUCT geometry consts
D = dict(BX=191.1, BY=178.5, H=157.0, PORT_OD=150.0, PORT_ID=146.0, WALL=2.0,
         EAR_X=96.4, EAR_Y=118.7, NOTCH_X=70.0, LIP_Z0=5.0, LIP_Z1=13.5, PORT_CIRC_Z=132.0)


# ===================================================================== PAGE 6
def page_duct_views(pdf, mass):
    d = D; H = d["H"]; BX = d["BX"]; BY = d["BY"]
    fig = plt.figure(figsize=(16, 10))
    frame(fig, "INTAKE DUCT", "twistlock part 3 of 3 — lofted saddle->round transition duct",
          6, 6, "1:2.4",
          ["ALL DIMENSIONS IN MM.  THIRD-ANGLE PROJECTION.",
           "VIEWS DEPICT THE SOURCE SCAN (source_intake.stl); dims are measured nominals.",
           "THIN-WALL SHELL t2.0 (uniform).  TOP PORT " + DIA + "150 / " + DIA + "146 (circular by z132).",
           "BOTTOM MOUTH: open saddle trough, 2 side ears to |X|96 / Y119, sealing lip z5-13.5.",
           "MIRROR-SYMMETRIC ABOUT THE X=0 PLANE (median residual 0.10).",
           "REBUILD: ruled loft of analytic arc/line sections; body 1:1, mouth ears+open-top+lip."],
          material="ABS/PC (est.)", mass_g=mass)
    mesh = source_mesh("duct")

    # FRONT VIEW (left) — SOURCE scan, the saddle->circle transition silhouette
    ax = fig.add_axes([0.045, 0.30, 0.26, 0.62]); ax.set_aspect("equal"); ax.axis("off")
    ax.plot([0, 0], [0, H], color=GREY, lw=0.4, ls="-.")
    draw_lines(ax, mesh_lines(mesh, "front"), lw=0.4)
    vdim(ax, 0, H, -BX/2-16, "157.00", ext_from=-BX/2)
    hdim(ax, -BX/2, BX/2, H+12, "191.10  (ears)", ext_from=BX/2)
    ddim(ax, d["PORT_OD"], 90, f"{DIA}150")
    leader(ax, d["EAR_X"], 4, BX/2+8, 30, f"ear |X| 96.4\nz0-7", color=RED)
    leader(ax, d["NOTCH_X"], -2, -BX/2-6, -24, f"clip notch |X|70", color=RED)
    ax.text(0, -34, "FRONT VIEW", ha="center", fontsize=8, color=INK, fontweight="bold")
    section_line(ax, 0, -22, H+4, "A")
    ax.set_xlim(-BX/2-34, BX/2+30); ax.set_ylim(-38, H+22)

    # SECTION A-A (middle) — REAL planar cut of the source mesh (x=0): shows the 2mm shell + mouth
    ax = fig.add_axes([0.345, 0.30, 0.26, 0.62]); ax.set_aspect("equal"); ax.axis("off")
    for poly in mesh_section(mesh, [1, 0, 0], "side"):
        ax.add_patch(MplPolygon(poly, closed=True, fill=False, hatch="////", edgecolor=INK, lw=0.55))
    vdim(ax, 0, H, BY/2+16, "157.00", ext_from=BY/2)
    leader(ax, 0, H-1, BY/2+6, H+6, f"wall t2.0 / port {DIA}146 ID")
    leader(ax, -BY/2+10, 9, -BY/2-12, 30, f"sealing lip\nz5-13.5", color=RED)
    ax.text(0, -34, "SECTION A-A  (source cut, x=0)", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-BY/2-26, BY/2+34); ax.set_ylim(-38, H+22)

    # TOP VIEW (lower-right) — SOURCE scan looking down: round port over the saddle/ear outline
    ax = fig.add_axes([0.63, 0.30, 0.34, 0.30]); ax.set_aspect("equal"); ax.axis("off")
    centerlines(ax)
    draw_lines(ax, mesh_lines(mesh, "top"), lw=0.35)
    ddim(ax, d["PORT_OD"], -45, f"{DIA}150")
    hdim(ax, -BX/2, BX/2, -BY/2-12, "191.10", ext_from=-BY/2)
    vdim(ax, -BY/2, BY/2, BX/2+12, "178.50", ext_from=BX/2)
    ax.text(0, -BY/2-22, "TOP VIEW", ha="center", fontsize=8, color=INK, fontweight="bold")
    ax.set_xlim(-BX/2-26, BX/2+26); ax.set_ylim(-BY/2-26, BY/2+14)

    # ISOMETRIC (upper-right) — shaded SOURCE scan
    ax3 = fig.add_axes([0.63, 0.60, 0.34, 0.34], projection="3d")
    render_meshes(ax3, [(os.path.join(HERE, SRC["duct"]), (0.72, 0.78, 0.86), 0.0)], elev=18, azim=-58)
    fig.text(0.80, 0.93, "ISOMETRIC — SOURCE SCAN", ha="center", fontsize=8, fontweight="bold", color=INK)
    pdf.savefig(fig); fig.savefig(os.path.join(HERE, "sheet6_duct_views.png"), dpi=140)
    plt.close(fig); print("page 6 (duct views) done")


def main():
    def mass(path):
        m = _load(path); return m.volume/1000.0*DENSITY
    masses = {"bezel": mass(os.path.join(HERE, "outputs_bezel", "assembly.stl")),
              "flange": mass(os.path.join(HERE, "outputs_flange", "assembly.stl")),
              "duct": mass(os.path.join(HERE, "outputs_reb", "duct.stl"))}
    class _NullPdf:                                  # PNG sheets still write if every PDF is locked
        def savefig(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
    pdf, pdf_path = _NullPdf(), None
    for name in ("twistlock_drawings.pdf", "twistlock_drawings.v2.pdf"):
        p = os.path.join(HERE, name)
        try:                                         # probe the lock (PdfPages opens lazily)
            with open(p, "a+b"):
                pass
            pdf, pdf_path = PdfPages(p), p
            break
        except PermissionError:                      # open in a viewer -> try next / fall through
            continue
    with pdf:
        page_assembly(pdf, masses)
        page_bezel_views(pdf, masses["bezel"])
        page_bezel_detail(pdf, masses["bezel"])
        page_flange_views(pdf, masses["flange"])
        page_flange_detail(pdf, masses["flange"])
        page_duct_views(pdf, masses["duct"])
    print("wrote", pdf_path or "(PNG sheets only — all PDF targets locked, close the viewer to refresh the PDF)")


if __name__ == "__main__":
    main()
