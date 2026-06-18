"""Self-contained source-vs-rebuild comparison viewer (three.js, embedded STL, no server/WASM).

Source mesh (orange ghost) overlaid on the rebuild (blue solid), aligned in the same frame.
Toggle part (bezel/flange) and source/rebuild visibility. Writes spike/compare_viewer.html.
"""
import os, base64
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))


def centered_source(name):
    m = trimesh.load(os.path.join(HERE, f"source_{name}.stl"))
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    c = m.bounds.mean(axis=0)
    m.apply_translation([-c[0], -c[1], -m.bounds[0][2]])      # XY centre, base z=0 (matches rebuild)
    return m


def rebuild(name):
    m = trimesh.load(os.path.join(HERE, f"outputs_{name}", "assembly.stl"))
    return m.dump(concatenate=True) if isinstance(m, trimesh.Scene) else m


def b64(m):
    return base64.b64encode(m.export(file_type="stl")).decode()

meshes = {"sb": centered_source("bezel"), "rb": rebuild("bezel"),
          "sf": centered_source("flange"), "rf": rebuild("flange")}
B = {k: b64(v) for k, v in meshes.items()}
print({k: f"{len(v)//1024}KB" for k, v in B.items()}, flush=True)

html = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>reSHape — source vs rebuild</title>
<style>
 html,body{margin:0;height:100%;background:#0d1117;color:#c9d1d9;font:13px system-ui,sans-serif;overflow:hidden}
 #bar{position:fixed;top:0;left:0;right:0;padding:8px 12px;background:#161b22cc;border-bottom:1px solid #30363d;z-index:5;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
 button{background:#0d1117;color:#c9d1d9;border:1px solid #30363d;border-radius:6px;padding:5px 12px;cursor:pointer;font:inherit}
 button.on{background:#238636;color:#fff;border-color:#238636;font-weight:600}
 b{color:#58a6ff} .src{color:#e3873a} .reb{color:#58a6ff}
 #c{position:fixed;inset:0}
</style></head><body>
<div id="bar">
  <span>part:</span>
  <button id="pB" class="on">Bezel</button><button id="pF">Flange</button>
  <span style="margin-left:12px">show:</span>
  <button id="tS" class="on"><span class="src">■</span> source (ghost)</button>
  <button id="tR" class="on"><span class="reb">■</span> rebuild</button>
  <span style="margin-left:12px;opacity:.7">drag orbit · scroll zoom · orange = source proud of rebuild</span>
</div>
<canvas id="c"></canvas>
<script type="importmap">{"imports":{
 "three":"https://unpkg.com/three@0.160.0/build/three.module.js",
 "three/addons/":"https://unpkg.com/three@0.160.0/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import {STLLoader} from 'three/addons/loaders/STLLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const B=%%B64%%;
function geom(s){const bin=atob(s);const u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);return new STLLoader().parse(u.buffer);}
const ren=new THREE.WebGLRenderer({canvas:document.getElementById('c'),antialias:true});
ren.setPixelRatio(devicePixelRatio);
const scene=new THREE.Scene();scene.background=new THREE.Color(0x0d1117);
const cam=new THREE.PerspectiveCamera(40,1,0.1,5000);
scene.add(new THREE.HemisphereLight(0xffffff,0x404050,1.1));
const d=new THREE.DirectionalLight(0xffffff,1.6);d.position.set(1,2,3);scene.add(d);
const ctr=new OrbitControls(cam,ren.domElement);
const root=new THREE.Group();root.rotation.x=-Math.PI/2;scene.add(root);// Z-up -> Y-up
function mat(c,op){return new THREE.MeshStandardMaterial({color:c,transparent:op<1,opacity:op,metalness:0.05,roughness:0.65,side:THREE.DoubleSide,depthWrite:op>=1});}
function mk(g,c,op){const m=new THREE.Mesh(geom(g),mat(c,op));root.add(m);return m;}
const parts={
 bezel:{s:mk(B.sb,0xe3873a,0.45),r:mk(B.rb,0x4f86c6,1.0)},
 flange:{s:mk(B.sf,0xe3873a,0.45),r:mk(B.rf,0x4f86c6,1.0)}};
let cur='bezel',showS=true,showR=true;
function frame(){const box=new THREE.Box3().setFromObject(parts[cur].r);const s=new THREE.Sphere();box.getBoundingSphere(s);
 const c=s.center;cam.position.set(c.x+s.radius*2.2,c.y+s.radius*1.2,c.z+s.radius*2.2);ctr.target.copy(c);ctr.update();}
function upd(){for(const k in parts){const on=k===cur;parts[k].s.visible=on&&showS;parts[k].r.visible=on&&showR;}}
function resize(){const w=innerWidth,h=innerHeight;ren.setSize(w,h);cam.aspect=w/h;cam.updateProjectionMatrix();}
addEventListener('resize',resize);resize();upd();frame();
const $=id=>document.getElementById(id);
$('pB').onclick=()=>{cur='bezel';$('pB').classList.add('on');$('pF').classList.remove('on');upd();frame();};
$('pF').onclick=()=>{cur='flange';$('pF').classList.add('on');$('pB').classList.remove('on');upd();frame();};
$('tS').onclick=()=>{showS=!showS;$('tS').classList.toggle('on',showS);upd();};
$('tR').onclick=()=>{showR=!showR;$('tR').classList.toggle('on',showR);upd();};
(function loop(){requestAnimationFrame(loop);ctr.update();ren.render(scene,cam);})();
</script></body></html>"""

import json
html = html.replace("%%B64%%", json.dumps(B))
out = os.path.join(HERE, "compare_viewer.html")
with open(out, "w", encoding="utf-8") as fh:
    fh.write(html)
print("wrote", out, f"({os.path.getsize(out)//1024} KB)", flush=True)
