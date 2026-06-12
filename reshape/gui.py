"""Simple desktop UI: pick a local part, write the STEP beside it.

Tkinter only (ships with Python), so it runs in the same conda env that has
OpenCASCADE. The output STEP is written to the original part's folder with the
same name and a .step extension.
"""
from __future__ import annotations

import threading
from pathlib import Path

from .pipeline import convert

SUPPORTED = [
    ("3D parts", "*.stl *.STL *.3mf *.3MF *.obj *.OBJ *.ply *.PLY"),
    ("All files", "*.*"),
]


def verdict_banner(report):
    """Map a FidelityReport to (banner_text, tk_color)."""
    text = {
        "pass": "PASS - output matches the input",
        "warn": "WARN - output mostly matches (see details)",
        "fail": "FAIL - output does NOT match the input",
    }[report.verdict]
    color = {"pass": "green", "warn": "orange", "fail": "red"}[report.verdict]
    return f"[{report.verdict.upper()}] {text}", color


def method_banner(method):
    """Banner for a non-analytic method, or None when analytic was used."""
    if method == "mesh-fallback":
        return ("[MESH FALLBACK] faithful tessellated STEP "
                "(analytic reconstruction failed)", "#1565c0")
    return None


def convert_beside_original(part_path) -> tuple[Path, dict]:
    """Convert `part_path` and write `<name>.step` in the same folder.

    Returns (output_path, summary). This is the headless core the GUI calls.
    """
    part_path = Path(part_path)
    out_path = part_path.with_suffix(".step")
    summary = convert(part_path, out_path)
    return out_path, summary


# --------------------------------------------------------------------------- UI

def main() -> int:
    import tkinter as tk
    from tkinter import filedialog, scrolledtext

    root = tk.Tk()
    root.title("STL → STEP  (analytic reconstruction)")
    root.geometry("720x860")

    top = tk.Frame(root, padx=12, pady=12)
    top.pack(fill="x")

    tk.Label(
        top,
        text="Pick a mechanical part (STL / 3MF). The STEP is written next to it.",
        font=("Segoe UI", 10),
    ).pack(anchor="w")

    status = tk.StringVar(value="Ready.")
    img_holder: dict = {}
    log = scrolledtext.ScrolledText(root, height=12, font=("Consolas", 9))
    log.pack(fill="both", expand=True, padx=12, pady=(0, 8))

    def write(line: str) -> None:
        log.insert("end", line + "\n")
        log.see("end")
        root.update_idletasks()

    def _render_png(path: Path, out_path: Path):
        """Heavy work (worker thread): tessellate input + STEP, save side-by-side PNG."""
        import tempfile
        from .io_mesh import load_mesh
        from .verify import step_to_mesh
        from .render import render_comparison
        from OCC.Core.STEPControl import STEPControl_Reader
        from OCC.Core.IFSelect import IFSelect_RetDone
        reader = STEPControl_Reader()
        if reader.ReadFile(str(out_path)) != IFSelect_RetDone:
            return None
        reader.TransferRoots()
        out_mesh = step_to_mesh(reader.OneShape())
        in_mesh = load_mesh(path)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            png_path = f.name
        render_comparison(in_mesh, out_mesh, png_path, labels=("INPUT", "STEP output"))
        return png_path

    def _show_result(out_path, summary, png_path) -> None:
        """All UI mutation (main thread only — Tk is not thread-safe)."""
        write(
            "  planes={planes}  cylinders={cylinders}  cones={cones}  "
            "spheres={spheres}  tori={tori}  faces={faces}".format(**summary)
        )
        write(f"✓ saved: {out_path}")

        rep = summary.get("fidelity")
        if rep is not None:
            for line in rep.summary().splitlines():
                write(line)
            banner, color = verdict_banner(rep)
            status.set(banner)
            status_label.config(fg=color)
        else:
            status.set(f"Done - saved {out_path.name}")
            status_label.config(fg="black")

        mb = method_banner(summary.get("method"))
        if mb is not None:
            text, color = mb
            status.set(text)
            status_label.config(fg=color)
            write(text)

        if png_path:
            try:
                from PIL import Image, ImageTk
                im = Image.open(png_path)
                w, h = im.size
                scale = min(1.0, 660 / w)
                if scale < 1.0:
                    im = im.resize((int(w * scale), int(h * scale)))
                photo = ImageTk.PhotoImage(im)
                img_label.config(image=photo)
                img_holder["img"] = photo   # keep a live reference
            except Exception as e:
                write(f"  [preview unavailable: {type(e).__name__}: {e}]")

    def _show_error(path: Path, msg: str) -> None:
        write(f"✗ Could not reconstruct {path.name}.")
        write("  reSHape handles mechanical/prismatic parts (planes, "
              "cylinders, cones, spheres, tori).")
        write("  Organic / freeform / scanned shapes are out of scope.")
        write(f"  [detail: {msg}]")
        status.set("Could not reconstruct — see log.")
        status_label.config(fg="red")

    def run(path: Path) -> None:
        try:
            root.after(0, lambda: (status.set(f"Converting {path.name} …"),
                                   status_label.config(fg="black"),
                                   write(f"\n→ {path}")))
            out_path, summary = convert_beside_original(path)
            try:
                png_path = _render_png(path, out_path)
            except Exception:
                png_path = None   # a render failure must never hide the result
            root.after(0, lambda: _show_result(out_path, summary, png_path))
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            root.after(0, lambda: _show_error(path, msg))
        finally:
            root.after(0, lambda: choose_btn.config(state="normal"))

    def choose() -> None:
        paths = filedialog.askopenfilenames(
            title="Choose part(s)", filetypes=SUPPORTED
        )
        if not paths:
            return
        choose_btn.config(state="disabled")
        # run off the UI thread so the window stays responsive
        threading.Thread(
            target=lambda: [run(Path(p)) for p in paths] or root.after(0, lambda: None),
            daemon=True,
        ).start()

    btns = tk.Frame(top, pady=8)
    btns.pack(anchor="w")
    choose_btn = tk.Button(btns, text="Choose part…", command=choose,
                           font=("Segoe UI", 10), padx=14, pady=4)
    choose_btn.pack(side="left")

    status_label = tk.Label(root, textvariable=status, anchor="w", relief="sunken",
                            padx=8, font=("Segoe UI", 10, "bold"))
    status_label.pack(fill="x", side="bottom")

    img_label = tk.Label(root)            # reused each run (input-vs-output preview)
    img_label.pack(side="bottom", pady=(0, 4))

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
