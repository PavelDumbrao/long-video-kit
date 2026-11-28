#!/usr/bin/env python3
"""Вертикальный Shorts/Reels 1080×1920 из длинного ролика:
аватар-хук (~10 с) → звук урока с вырезанными лишними фразами + крупные карточки по словам → аватар-призыв.

python3 templates/shorts/build_shorts.py work/shorts/s1/spec.json
→ work/shorts/s1/proj/ (index.html + assets/). Рендер: templates/node_modules/.bin/hyperframes render work/shorts/s1/proj -o raw.mp4
Пути в spec: относительно папки spec.json. Поля:
  slug, topic (чип сверху, коротко), scenes (html-файл сцен, см. scenes/example_ban.html),
  src (длинный ролик или его звук), words (words.json длинного ролика [{w,s,e}]), start, end (секунды отрезка),
  offset (сдвиг звука относительно words, обычно 0), keep [[i0,i1], ...] (индексы слов внутри [start,end], которые ОСТАВИТЬ),
  intro/outro: {"video": mp4 1080×1920 (звук игнорируется), "audio": wav/mp3/mp4 с голосом, "words": json [{w,s,e}] этого голоса}.
  cta (по желанию): {"title": "Напиши <span class=\"y\">«ИИ»</span><br>в комментариях", "sub": "пришлю гайды",
       "chip": "Подписывайся: только польза", "word": "ии", "chip_word": "подписывайся"}
       word: слово призыва, на котором карточка встряхивается; chip_word: слово, на котором появляется плашка.
Печатает куски «первые слова … последние слова»: проверь, что фразы не обрезаны.
"""
import json, math, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import prepare

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
GAP = 0.12
PRE, POST = 0.08, 0.14
# как показывать слово в субтитрах (голос мог сказать «Клод», а на экране нужно «Claude»): дополняй под свою тему
DISPLAY = {"Клод": "Claude", "Клод?": "Claude?", "ИИ,": "«ИИ»,", "ИИ": "«ИИ»", "ии,": "«ИИ»,", "ии": "«ИИ»"}


def sh(*a):
    subprocess.run(a, check=True)


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]).decode())


def norm(w):
    return re.sub(r"[«»—–\-.,?!:;…\"\s]", "", w.lower()).replace("ё", "е")


def main(spec_path):
    SD = os.path.dirname(os.path.abspath(spec_path))
    sp = json.load(open(spec_path, encoding="utf-8"))
    rel = lambda p: p if os.path.isabs(p) else os.path.join(SD, p)
    for k in ("src", "words", "scenes"):
        sp[k] = rel(sp[k])
    for part in ("intro", "outro"):
        sp[part] = {k: rel(v) for k, v in sp[part].items()}
    slug = sp["slug"]
    P = os.path.join(SD, "proj")
    A = os.path.join(P, "assets")
    if os.path.isdir(P):
        shutil.rmtree(P)
    os.makedirs(A)
    fonts = prepare(P)
    tmp = os.path.join(P, "_a"); os.makedirs(tmp)

    # --- аватар: видео без звука, кадр 30 к/с с ключевым кадром каждую секунду (так HyperFrames режет без сбоев) ---
    for part in ("intro", "outro"):
        sh("ffmpeg", "-v", "error", "-y", "-i", sp[part]["video"], "-an", "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
           "-r", "30", "-g", "30", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", os.path.join(A, part + ".mp4"))
    I = dur(os.path.join(A, "intro.mp4"))
    O = dur(os.path.join(A, "outro.mp4"))
    L0 = round(I + GAP, 3)

    # --- урок: куски по индексам слов ---
    S, E, off = sp["start"], sp["end"], sp["offset"]
    _lw = json.load(open(sp["words"], encoding="utf-8"))
    _lw = _lw.get("words", _lw) if isinstance(_lw, dict) else _lw
    lw = [w for w in _lw if S - 0.05 <= (w["s"] + w["e"]) / 2 <= E + 0.05]
    W, pieces, G = [], [], L0
    for k, (i0, i1) in enumerate(sp["keep"]):
        i1 = min(i1, len(lw) - 1)
        print("кусок %d: «%s … %s»" % (k, " ".join(w["w"] for w in lw[i0:i0 + 4]), " ".join(w["w"] for w in lw[max(i0, i1 - 3):i1 + 1])))
        a = lw[i0]["s"] - PRE
        b = lw[i1]["e"] + POST
        if i1 + 1 < len(lw):
            b = min(b, lw[i1 + 1]["s"] - 0.02)
        pf = os.path.join(tmp, "p%d.wav" % k)
        sh("ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (a + off), "-t", "%.3f" % (b - a), "-i", sp["src"], "-vn",
           "-af", "afade=t=in:d=0.02,afade=t=out:st=%.3f:d=0.03" % (b - a - 0.03), "-ar", "48000", "-ac", "2", pf)
        pieces.append(pf)
        for w in lw[i0:i1 + 1]:
            W.append({"w": w["w"], "n": norm(w["w"]), "s": round(G + w["s"] - a, 3), "e": round(G + w["e"] - a, 3)})
        G += b - a
    LAST = W[-1]["e"]
    O0 = round(G + GAP, 3)
    total = math.ceil((O0 + O) * FPS) / FPS

    # звук: интро | урок | аутро, каждый блок к −16 LUFS, финал −14
    lst = os.path.join(tmp, "l.txt")
    open(lst, "w").write("".join("file '%s'\n" % p for p in pieces))
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-af", "loudnorm=I=-16:TP=-1.5",
       "-ar", "48000", "-ac", "2", os.path.join(tmp, "lesson.wav"))
    sh("ffmpeg", "-v", "error", "-y", "-i", sp["intro"]["audio"], "-af",
       "loudnorm=I=-16:TP=-1.5,apad,atrim=0:%.3f" % L0, "-ar", "48000", "-ac", "2", os.path.join(tmp, "i.wav"))
    sh("ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, "lesson.wav"), "-af",
       "apad,atrim=0:%.3f" % (O0 - L0), "-ar", "48000", "-ac", "2", os.path.join(tmp, "m.wav"))
    sh("ffmpeg", "-v", "error", "-y", "-i", sp["outro"]["audio"], "-af",
       "loudnorm=I=-16:TP=-1.5,apad,atrim=0:%.3f" % (total - O0), "-ar", "48000", "-ac", "2", os.path.join(tmp, "o.wav"))
    sh("ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, "i.wav"), "-i", os.path.join(tmp, "m.wav"), "-i",
       os.path.join(tmp, "o.wav"), "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1,loudnorm=I=-14:TP=-1.5",
       "-ar", "48000", "-b:a", "192k", os.path.join(A, "voice.m4a"))
    shutil.rmtree(tmp)

    HW = [{"w": w["w"], "n": norm(w["w"]), "s": round(w["s"], 3), "e": round(w["e"], 3)}
          for w in json.load(open(sp["intro"]["words"], encoding="utf-8"))]
    OW = [{"w": w["w"], "n": norm(w["w"]), "s": round(O0 + w["s"], 3), "e": round(O0 + w["e"], 3)}
          for w in json.load(open(sp["outro"]["words"], encoding="utf-8"))]

    # --- субтитры: все три блока ---
    groups, cur = [], []
    for block in (HW, W):
        for w in block:
            t = DISPLAY.get(w["w"], w["w"])
            if cur and (len(cur) >= 3 or len(" ".join(x[0] for x in cur) + " " + t) > 18):
                groups.append(cur); cur = []
            cur.append((t, w["s"], w["e"]))
            if re.search(r"[.,!?…:;»]$", w["w"]):
                groups.append(cur); cur = []
        if cur:
            groups.append(cur); cur = []
    cap_html, cap_js = [], []
    for gi, gr in enumerate(groups):
        st = gr[0][1]
        en = min(gr[-1][2] + 0.8, groups[gi + 1][0][1] - 0.02 if gi + 1 < len(groups) else total)
        spans = " ".join('<span id="cw%d_%d">%s</span>' % (gi, k, x[0]) for k, x in enumerate(gr))
        cap_html.append('<div class="cg" id="cg%d">%s</div>' % (gi, spans))
        cap_js.append({"id": "cg%d" % gi, "s": st, "e": round(en, 3), "w": [x[1] for x in gr]})

    scenes = open(sp["scenes"], encoding="utf-8").read()
    if "<!--JS-->" not in scenes:
        sys.exit("В файле сцен нет строки <!--JS--> (HTML сверху, анимации снизу), см. scenes/example_ban.html")
    html_part, js_part = scenes.split("<!--JS-->", 1)
    tpl = open(os.path.join(HERE, "tpl.html"), encoding="utf-8").read()
    repl = {"FONTS": fonts, "TOTAL": total, "SCENES": html_part, "SCENES_JS": js_part,
            "W": json.dumps(W, ensure_ascii=False), "HW": json.dumps(HW, ensure_ascii=False),
            "OW": json.dumps(OW, ensure_ascii=False), "CAPS": "\n".join(cap_html), "CAPS_JS": json.dumps(cap_js),
            "I": round(I, 3), "L0": L0, "LAST": LAST, "O0": O0, "OD": round(O, 3), "TOPIC": sp["topic"]}
    cta = {"title": 'Напиши <span class="y">«ИИ»</span><br>в комментариях', "sub": "пришлю гайды",
           "chip": "Подписывайся: только польза", "word": "ии", "chip_word": "подписывайся"}
    cta.update(sp.get("cta") or {})
    repl.update({"CTA_TITLE": cta["title"], "CTA_SUB": cta["sub"], "CTA_CHIP": cta["chip"],
                 "CTA_WORD": norm(cta["word"]), "CTA_CHIP_WORD": norm(cta["chip_word"])})
    for k, v in repl.items():
        tpl = tpl.replace("@@" + k + "@@", str(v))
    left = re.findall(r"@@[A-Z_0-9]+@@", tpl)
    if left:
        sys.exit("не подставлено: %s" % left)
    open(os.path.join(P, "index.html"), "w", encoding="utf-8").write(tpl)
    print("%s: интро %.2f с, урок %.2f-%.2f с (последнее слово %.2f), аутро с %.2f, всего %.2f с, субтитров %d"
          % (slug, I, L0, G, LAST, O0, total, len(groups)))


if __name__ == "__main__":
    main(sys.argv[1])
