#!/usr/bin/env python3
"""Листы кадров каждые 0,5 с со временем и словами речи: чтобы агент проверял ролик глазами, а не «на слух».

python3 scripts/frames_05s.py video.mp4 --out work/qa [--words words.json] [--from 0] [--to 60] [--step 0.5] [--cols 6]
Выход: work/qa/sheet_000.jpg, sheet_001.jpg … (по 30 кадров на лист, подпись: время + слова в этот момент).
Смотри каждый лист: текст не обрезан, не налезает на лицо, нет пустых/чёрных кадров, графика совпадает со словами.
"""
import argparse, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import dur

p = argparse.ArgumentParser()
p.add_argument("video"); p.add_argument("--out", required=True); p.add_argument("--words", default=None)
p.add_argument("--from", dest="t0", type=float, default=0); p.add_argument("--to", dest="t1", type=float, default=None)
p.add_argument("--step", type=float, default=0.5); p.add_argument("--cols", type=int, default=6); p.add_argument("--per", type=int, default=30)
a = p.parse_args()
os.makedirs(a.out, exist_ok=True)
t1 = a.t1 or dur(a.video)
W = json.load(open(a.words, encoding="utf-8")) if a.words else []
if isinstance(W, dict):
    W = W.get("words", [])
tmp = tempfile.mkdtemp()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.t0), "-to", str(t1), "-i", a.video,
                "-vf", f"fps={1 / a.step},scale=360:-2", os.path.join(tmp, "f%05d.jpg")], check=True)
files = sorted(os.listdir(tmp))
font = None
for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"):
    if os.path.exists(f):
        font = ImageFont.truetype(f, 15); break
font = font or ImageFont.load_default()


def said(t):
    return " ".join(w["w"] for w in W if w["s"] <= t + 0.5 and w["e"] >= t - 0.5)[:60]


for si in range(0, len(files), a.per):
    batch = files[si:si + a.per]
    im0 = Image.open(os.path.join(tmp, batch[0])); fw, fh = im0.size
    rows = -(-len(batch) // a.cols); cap = 40
    sheet = Image.new("RGB", (a.cols * fw, rows * (fh + cap)), "white")
    d = ImageDraw.Draw(sheet)
    for k, f in enumerate(batch):
        t = a.t0 + (si + k) * a.step
        x, y = (k % a.cols) * fw, (k // a.cols) * (fh + cap)
        sheet.paste(Image.open(os.path.join(tmp, f)), (x, y))
        d.text((x + 4, y + fh + 2), f"{int(t // 60)}:{t % 60:05.2f}", fill="black", font=font)
        d.text((x + 4, y + fh + 20), said(t), fill=(160, 0, 0), font=font)
    out = os.path.join(a.out, f"sheet_{si // a.per:03d}.jpg")
    sheet.save(out, quality=82)
    print(out)
