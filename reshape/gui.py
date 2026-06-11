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
    root.geometry("640x440")

    top = tk.Frame(root, padx=12, pady=12)
    top.pack(fill="x")

    tk.Label(
        top,
        text="Pick a mechanical part (STL / 3MF). The STEP is written next to it.",
        font=("Segoe UI", 10),
    ).pack(anchor="w")

    status = tk.StringVar(value="Ready.")
    log = scrolledtext.ScrolledText(root, height=16, font=("Consolas", 9))
    log.pack(fill="both", expand=True, padx=12, pady=(0, 8))

    def write(line: str) -> None:
        log.insert("end", line + "\n")
        log.see("end")
        root.update_idletasks()

    def run(path: Path) -> None:
        try:
            status.set(f"Converting {path.name} …")
            write(f"\n→ {path}")
            out_path, summary = convert_beside_original(path)
            write(
                "  planes={planes}  cylinders={cylinders}  cones={cones}  "
                "spheres={spheres}  tori={tori}  faces={faces}".format(**summary)
            )
            write(f"✓ saved: {out_path}")
            status.set(f"Done — saved {out_path.name}")
        except Exception as e:
            write(f"✗ Could not reconstruct {path.name}.")
            write("  reSHape handles mechanical/prismatic parts (planes, "
                  "cylinders, cones, spheres, tori).")
            write("  Organic / freeform / scanned shapes are out of scope.")
            write(f"  [detail: {type(e).__name__}: {e}]")
            status.set("Could not reconstruct — see log.")
        finally:
            choose_btn.config(state="normal")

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

    tk.Label(root, textvariable=status, anchor="w", relief="sunken",
             padx=8).pack(fill="x", side="bottom")

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
