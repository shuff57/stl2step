"""Build a self-contained browser viewer for the rebuilt parts.

Embeds the geometry as a base64 GLB inside a single HTML file using <model-viewer>, so it
renders reliably in any browser with no server / websocket / connection-order issues.

Run: PYTHONUTF8=1 python spike/make_viewer.py  ->  spike/parts_viewer.html
"""
import os, base64
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


def load(rel, color):
    m = trimesh.load(os.path.join(HERE, rel))
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    m.visual.face_colors = color
    return m


bez = load("outputs_bezel/assembly.stl", [70, 130, 180, 255])     # steel blue
fla = load("outputs_flange/assembly.stl", [125, 135, 145, 255])   # slate

# place side by side, then convert CAD Z-up -> glTF Y-up so they stand upright
bez.apply_translation([190, 0, 0])
scene = trimesh.Scene([fla, bez])
scene.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))

glb = scene.export(file_type="glb")
b64 = base64.b64encode(glb).decode()
print(f"glb {len(glb)/1024:.0f} KB -> html {len(b64)/1024:.0f} KB base64", flush=True)

html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Twistlock — rebuilt parts</title>
<script type="module"
  src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js"></script>
<style>
  html,body{{margin:0;height:100%;background:#0e1116;color:#cbd5e1;font-family:system-ui,sans-serif}}
  model-viewer{{width:100vw;height:100vh;--poster-color:#0e1116}}
  .tag{{position:fixed;top:12px;left:16px;font-size:14px;opacity:.85;z-index:2}}
  .tag b{{color:#7fb2ff}}
</style></head>
<body>
  <div class="tag"><b>flange_rebuild</b> (slate) &nbsp;·&nbsp; <b>bezel_rebuild</b> (blue) —
     drag to orbit, scroll to zoom</div>
  <model-viewer src="data:model/gltf-binary;base64,{b64}"
     camera-controls auto-rotate touch-action="pan-y"
     shadow-intensity="1" exposure="1.15" environment-image="neutral"
     camera-orbit="45deg 70deg auto"></model-viewer>
</body></html>"""

out = os.path.join(HERE, "parts_viewer.html")
with open(out, "w", encoding="utf-8") as fh:
    fh.write(html)
print("wrote", out)
