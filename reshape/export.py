"""Stage 6 -- export: write a BREP shape to a STEP file (AP214)."""
from __future__ import annotations

from pathlib import Path

from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCC.Core.Interface import Interface_Static
from OCC.Core.IFSelect import IFSelect_RetDone


def write_step(shape, path: str | Path) -> None:
    Interface_Static.SetCVal("write.step.schema", "AP214")
    writer = STEPControl_Writer()
    writer.Transfer(shape, STEPControl_AsIs)
    status = writer.Write(str(path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"STEP write failed for {path}")
