"""Command-line entry point: reshape part.stl -o part.step"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pipeline import convert


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="reshape",
        description="reSHape: reconstruct a STEP BREP solid with analytic "
        "geometry (planes, cylinders, cones, spheres) from an STL/3MF mesh.",
    )
    ap.add_argument("stl", type=Path, help="input STL file")
    ap.add_argument("-o", "--out", type=Path, help="output STEP file "
                    "(default: input with .step extension)")
    ap.add_argument("--feature-angle", type=float, default=25.0,
                    help="dihedral angle (deg) that separates surfaces "
                    "(default: 25)")
    ap.add_argument("--tol", type=float, default=None,
                    help="fitting tolerance (default: 1%% of bbox diagonal)")
    ap.add_argument("--strict", action="store_true",
                    help="exit non-zero and refuse to write if fidelity fails")
    ap.add_argument("--no-fallback", action="store_true",
                    help="do not fall back to a tessellated STEP; refuse "
                    "(exit 1) if analytic reconstruction fails")
    ap.add_argument("--report", action="store_true",
                    help="print the full fidelity report as JSON")
    args = ap.parse_args(argv)

    out = args.out or args.stl.with_suffix(".step")

    from .verify import LowFidelityError
    on_fail = "raise" if args.strict else "warn"
    try:
        summary = convert(args.stl, out, feature_angle_deg=args.feature_angle,
                          tol=args.tol, on_fail=on_fail,
                          fallback=not args.no_fallback)
    except LowFidelityError as e:
        print(f"{args.stl}: REFUSED - low fidelity", file=sys.stderr)
        print(e.report.summary(), file=sys.stderr)
        return 1
    except Exception as e:
        print(f"{args.stl}: REFUSED - {type(e).__name__}: {e}", file=sys.stderr)
        return 1

    print(f"{args.stl} -> {summary['output']}")
    print(f"  regions   : {summary['regions']}  (raw segmentation)")
    print(f"  surfaces  : {summary['surfaces']}  (after merge)")
    print(f"  planes    : {summary['planes']}")
    print(f"  cylinders : {summary['cylinders']}")
    print(f"  cones     : {summary['cones']}")
    print(f"  spheres   : {summary['spheres']}")
    print(f"  tori      : {summary['tori']}")
    print(f"  faces     : {summary['faces']}")
    print(f"  method    : {summary['method']}")
    if summary["method"] == "mesh-fallback":
        print("  (analytic reconstruction failed; wrote a faithful tessellated STEP)")

    rep = summary["fidelity"]
    if rep is not None:
        print(rep.summary())
        if args.report:
            import json
            print(json.dumps({
                "verdict": rep.verdict, "score": rep.score,
                "volume_ratio": rep.volume_ratio, "area_ratio": rep.area_ratio,
                "mean_dev": rep.mean_dev, "max_dev": rep.max_dev,
                "watertight": rep.watertight, "messages": rep.messages,
            }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
