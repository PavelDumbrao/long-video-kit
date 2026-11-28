#!/usr/bin/env python3
"""Обложка 1280×720 для YouTube: крупный текст + лицо (кадр из аватара или фото) справа.

python3 templates/cover/make_cover.py --text "Забанили|Claude?" --sub "что делать" --face work/refs/portrait.jpg --out work/cover_a.png
Текст: строки через «|», 2-4 коротких слова, второе слово красится в жёлтый. Без лица: не передавай --face.
Кадр из аватара: ffmpeg -ss 3 -i work/avatar/hook_final.mp4 -frames:v 1 work/face.jpg
Делает маленький проект HyperFrames, рендерит 0,2 с и сохраняет первый кадр (локально, ~30 с).
"""
import argparse, html, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import prepare, T

p = argparse.ArgumentParser()
p.add_argument("--text", required=True); p.add_argument("--sub", default="")
p.add_argument("--face", default=None); p.add_argument("--out", required=True)
a = p.parse_args()
P = tempfile.mkdtemp(); fonts = prepare(P)
face = ""
if a.face:
    shutil.copy(a.face, os.path.join(P, "assets", "face.jpg"))
    face = '<img src="assets/face.jpg" style="position:absolute;right:0;top:0;height:720px;width:560px;object-fit:cover;-webkit-mask-image:linear-gradient(90deg,transparent,#000 30%)">'
lines = [html.escape(x) for x in a.text.split("|")]
big = "<br>".join(f'<span class="y">{l}</span>' if i == 1 else l for i, l in enumerate(lines))
open(os.path.join(P, "index.html"), "w", encoding="utf-8").write(f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<script src="assets/gsap.min.js"></script>
<style>{fonts}
html,body{{margin:0;background:#111216}}
#main{{position:relative;width:1280px;height:720px;overflow:hidden;background:radial-gradient(700px 500px at 80% 20%,rgba(255,200,61,.22),transparent 70%),#111216}}
.t{{position:absolute;left:60px;top:70px;width:{760 if a.face else 1160}px;font:900 104px/1.02 'Unbounded',sans-serif;color:#fff;-webkit-text-stroke:10px #0B0B0D;paint-order:stroke fill}}
.y{{color:#FFC83D}}
.s{{position:absolute;left:60px;bottom:60px;padding:16px 28px;border-radius:20px;background:#FF5050;color:#fff;font:800 46px/1 'Onest',sans-serif}}
</style></head><body>
<div id="main" data-composition-id="main" data-start="0" data-duration="0.2" data-width="1280" data-height="720" data-fps="30">
{face}<div class="t">{big}</div>{f'<div class="s">{html.escape(a.sub)}</div>' if a.sub else ''}
</div>
<script>const tl = gsap.timeline({{ paused: true }}); tl.set({{}}, {{}}, 0.2);
window.__timelines = window.__timelines || {{}}; window.__timelines["main"] = tl;</script>
</body></html>""")
mp4 = os.path.join(P, "c.mp4")
subprocess.run([os.path.join(T, "node_modules", ".bin", "hyperframes"), "render", P, "-o", mp4, "--quiet"], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-frames:v", "1", a.out], check=True)
print("обложка →", a.out)
