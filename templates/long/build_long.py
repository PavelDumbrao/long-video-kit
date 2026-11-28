#!/usr/bin/env python3
"""Длинный ролик 16:9 (1920×1080) на HyperFrames: блоки «аватар» и «голос + графика по словам».

python3 templates/long/build_long.py work/film.json → work/project/ (index.html + assets/)
Рендер: облако `python3 scripts/hf_render.py work/project --out work/raw.mp4` или локально
        `templates/node_modules/.bin/hyperframes render work/project -o work/raw.mp4`.

film.json (пути относительно папки film.json):
{
  "title": "Как я веду клиентов через ИИ-агента",      # чип темы сверху
  "voice": "voice/voice.wav", "words": "voice/words.json", "chapters": "voice/chapters.json",
  "scenes": "scenes.html",                               # графика всех глав (см. scenes/example.html)
  "img_dir": "img",                                      # (по желанию) картинки сцен, в HTML: assets/img/имя.png
  "blocks": [
    {"avatar": "avatar/hook_final.mp4", "words": "avatar/hook_words.json"},   # первые ~10 с: лицо
    {"voice": [1, 3]},                                                       # главы 1..3 голосом + графика
    {"avatar": "avatar/mid_final.mp4"},                                      # (по желанию) лицо в середине
    {"voice": [4, 6]},
    {"avatar": "avatar/cta_final.mp4", "words": "avatar/cta_words.json"}     # призыв в конце
  ]
}
Для варианта без аватара: только блоки {"voice": [...]}.
Для варианта «своя запись голоса / свой зум»: voice: твоя запись (wav), words: из scripts/stt.py, chapters: разметка глав
(можно одна глава на весь ролик: [{"n":1,"title":"…","s":0,"e":<длина>}]).
В scenes.html время берётся только словами: at('слово'): начало слова в фильме, at('слово', 2): третье такое слово,
atE('слово'): конец слова, CH[n].s / CH[n].e: начало и конец главы n в фильме.
"""
import json, math, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from common import prepare
from kitlib import sh, dur, norm

HERE = os.path.dirname(os.path.abspath(__file__))
GAP = 0.15
DISPLAY = {}  # как показывать слово в субтитрах: {"Клод": "Claude"}; дополняй под тему


def load_words(p):
    w = json.load(open(p, encoding="utf-8"))
    return w.get("words", w) if isinstance(w, dict) else w


def main(spec_path):
    SD = os.path.dirname(os.path.abspath(spec_path))
    sp = json.load(open(spec_path, encoding="utf-8"))
    rel = lambda p: p if os.path.isabs(p) else os.path.join(SD, p)
    P = os.path.join(SD, sp.get("project_dir", "project")); A = os.path.join(P, "assets")
    if os.path.isdir(P):
        shutil.rmtree(P)
    os.makedirs(A)
    fonts = prepare(P)
    img = rel(sp.get("img_dir", "img"))  # картинки и скриншоты сцен: work/img → project/assets/img
    if os.path.isdir(img):
        shutil.copytree(img, os.path.join(A, "img"))
    tmp = os.path.join(P, "_tmp"); os.makedirs(tmp)
    VW = load_words(rel(sp["words"])) if sp.get("words") else []
    CHS = json.load(open(rel(sp["chapters"]), encoding="utf-8")) if sp.get("chapters") else []
    voice = rel(sp["voice"]) if sp.get("voice") else None

    T, segs, vids, W, CAPW, CH = 0.0, [], [], [], [], {}
    for bi, b in enumerate(sp["blocks"]):
        seg = os.path.join(tmp, f"b{bi:02d}.wav")
        if "avatar" in b:
            src = rel(b["avatar"]); d = dur(src)
            name = f"face{bi:02d}.mp4"
            sh("ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080",
               "-r", "30", "-g", "30", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", os.path.join(A, name))
            sh("ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-af", f"loudnorm=I=-16:TP=-1.5,apad,atrim=0:{d + GAP:.3f}",
               "-ar", "48000", "-ac", "2", seg)
            vids.append((name, T, d))
            if b.get("words"):
                CAPW.append([{"w": w["w"], "s": T + w["s"], "e": T + w["e"]} for w in load_words(rel(b["words"]))])
            T += d + GAP
        else:
            c0, c1 = b["voice"]
            chs = [c for c in CHS if c0 <= c["n"] <= c1]
            a, e = chs[0]["s"], chs[-1]["e"]
            sh("ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{e - a:.3f}", "-i", voice,
               "-af", f"loudnorm=I=-16:TP=-1.5,apad,atrim=0:{e - a + GAP:.3f}", "-ar", "48000", "-ac", "2", seg)
            ww = [{"w": w["w"], "n": norm(w["w"]), "s": round(T + w["s"] - a, 3), "e": round(T + w["e"] - a, 3)}
                  for w in VW if a - 0.01 <= w["s"] < e]
            W += ww; CAPW.append(ww)
            for c in chs:
                CH[c["n"]] = {"title": c["title"], "s": round(T + c["s"] - a, 3), "e": round(T + c["e"] - a, 3)}
            T += e - a + GAP
        segs.append(seg)
    total = math.ceil(T * 30) / 30
    lst = os.path.join(tmp, "l.txt"); open(lst, "w").write("".join(f"file '{s}'\n" for s in segs))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-af", "loudnorm=I=-14:TP=-1.5",
       "-ar", "48000", "-b:a", "192k", os.path.join(A, "voice.m4a"))
    shutil.rmtree(tmp)

    # субтитры-караоке: 1-3 слова, до 22 знаков, разрыв после знаков препинания
    groups = []
    for block in CAPW:
        cur = []
        for w in block:
            t = DISPLAY.get(w["w"], w["w"])
            if cur and (len(cur) >= 3 or len(" ".join(x[0] for x in cur) + " " + t) > 22):
                groups.append(cur); cur = []
            cur.append((t, w["s"], w["e"]))
            if re.search(r"[.,!?…:;»]$", w["w"]):
                groups.append(cur); cur = []
        if cur:
            groups.append(cur)
    cap_html, cap_js = [], []
    for gi, gr in enumerate(groups):
        en = min(gr[-1][2] + 0.6, groups[gi + 1][0][1] - 0.02 if gi + 1 < len(groups) else total)
        cap_html.append('<div class="cg" id="cg%d">%s</div>' % (gi, " ".join('<span id="cw%d_%d">%s</span>' % (gi, k, x[0]) for k, x in enumerate(gr))))
        cap_js.append({"id": "cg%d" % gi, "s": round(gr[0][1], 3), "e": round(en, 3), "w": [round(x[1], 3) for x in gr]})

    vid_html = "\n  ".join(f'<video class="clip face" id="v{k}" src="assets/{n}" data-start="{s:.3f}" data-duration="{d:.3f}" data-media-start="0" data-track-index="1" muted playsinline></video>'
                           for k, (n, s, d) in enumerate(vids))
    faces_js = json.dumps([[round(s, 3), round(s + d, 3)] for _, s, d in vids])
    scenes = open(rel(sp["scenes"]), encoding="utf-8").read()
    html_part, js_part = scenes.split("<!--JS-->", 1) if "<!--JS-->" in scenes else (scenes, "")
    tpl = open(os.path.join(HERE, "tpl_long.html"), encoding="utf-8").read()
    repl = {"FONTS": fonts, "TOTAL": total, "VIDEOS": vid_html, "SCENES": html_part, "SCENES_JS": js_part,
            "W": json.dumps(W, ensure_ascii=False), "CH": json.dumps(CH, ensure_ascii=False), "FACES": faces_js,
            "CAPS": "\n  ".join(cap_html), "CAPS_JS": json.dumps(cap_js), "TITLE": sp.get("title", "")}
    for k, v in repl.items():
        tpl = tpl.replace("@@" + k + "@@", str(v))
    left = re.findall(r"@@[A-Z_0-9]+@@", tpl)
    if left:
        sys.exit("не подставлено: %s" % left)
    open(os.path.join(P, "index.html"), "w", encoding="utf-8").write(tpl)
    # все слова фильма во времени ролика: для субтитров, проверки кадрами и нарезки Shorts
    fw = sorted([{"w": w["w"], "s": round(w["s"], 3), "e": round(w["e"], 3)} for blk in CAPW for w in blk], key=lambda x: x["s"])
    json.dump(fw, open(os.path.join(SD, "film_words.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{P}: {total:.1f} с, блоков {len(sp['blocks'])}, лицо {len(vids)} раз, глав {len(CH)}, слов {len(W)}, субтитров {len(groups)}")


if __name__ == "__main__":
    main(sys.argv[1])
