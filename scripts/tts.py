#!/usr/bin/env python3
"""Голос с таймингами слов через официальный ElevenLabs (/with-timestamps).

python3 scripts/tts.py work/script.md --out work/voice [--voice ID] [--seed 7] [--pause 1.0] [--only 3]

script.md: главы разделены строкой, которая начинается с «## » (заголовок главы в голос не идёт).
Каждая глава озвучивается отдельным запросом (так дешевле переделать одну главу), между главами пауза.
Выход: voice.wav (48 кГц), voice.mp3 (послушать), words.json [{w,s,e}], chapters.json [{title,s,e}],
кэш глав в <out>/parts/ (повторный запуск не тратит символы; --only N переозвучит главу N).
"""
import argparse, base64, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need, http_json, sh, dur, save_json

p = argparse.ArgumentParser()
p.add_argument("script"); p.add_argument("--out", required=True)
p.add_argument("--voice", default=None); p.add_argument("--model", default=None)
p.add_argument("--seed", type=int, default=None); p.add_argument("--pause", type=float, default=1.0)
p.add_argument("--only", default=None, help="номера глав через запятую: переозвучить только их")
p.add_argument("--stability", type=float, default=0.25)
a = p.parse_args()

key = need("ELEVENLABS_API_KEY", "Возьми в ElevenLabs: Profile → API Keys.")
voice = a.voice or need("ELEVENLABS_VOICE_ID", "Voice ID из раздела Voices в ElevenLabs.")
model = a.model or os.environ.get("ELEVENLABS_MODEL", "eleven_v4_turbo")

raw = open(a.script, encoding="utf-8").read()
chunks = re.split(r"(?m)^##\s+(.*)$", raw)
chapters = []
if chunks[0].strip():
    chapters.append(("Вступление", chunks[0].strip()))
for i in range(1, len(chunks), 2):
    if chunks[i + 1].strip():
        chapters.append((chunks[i].strip(), chunks[i + 1].strip()))
if not chapters:
    sys.exit("Пустой сценарий")
P = os.path.join(a.out, "parts"); os.makedirs(P, exist_ok=True)
only = {int(x) for x in a.only.split(",")} if a.only else set()


def speak(n, text):
    mp3, js = f"{P}/ch{n:02d}.mp3", f"{P}/ch{n:02d}.json"
    if os.path.exists(js) and n not in only:
        return mp3, json.load(open(js, encoding="utf-8"))
    body = {"text": text, "model_id": model,
            "voice_settings": {"stability": a.stability, "similarity_boost": 0.8, "use_speaker_boost": True}}
    if a.seed is not None:
        body["seed"] = a.seed
    r = http_json(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                  body, headers={"xi-api-key": key}, timeout=300)
    open(mp3, "wb").write(base64.b64decode(r["audio_base64"]))
    al = r.get("alignment") or r.get("normalized_alignment")
    words, cur, s, pe = [], "", None, 0
    for c, st, en in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if c.isspace():
            if cur:
                words.append({"w": cur, "s": round(s, 3), "e": round(pe, 3)}); cur = ""
            continue
        if not cur:
            s = st
        cur += c; pe = en
    if cur:
        words.append({"w": cur, "s": round(s, 3), "e": round(pe, 3)})
    words = [w for w in words if not re.fullmatch(r"\[[^\]]*\]", w["w"])]  # теги эмоций [laughs] не слова
    json.dump(words, open(js, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"глава {n}: {len(words)} слов", flush=True)
    return mp3, words


W, CH, wavs, t = [], [], [], 0.0
for n, (title, text) in enumerate(chapters, 1):
    mp3, words = speak(n, text)
    wav = f"{P}/ch{n:02d}.wav"
    sh("ffmpeg", "-v", "error", "-y", "-i", mp3, "-ar", "48000", "-ac", "1", wav)
    d = dur(wav)
    CH.append({"n": n, "title": title, "s": round(t, 3), "e": round(t + d, 3)})
    W += [{"w": w["w"], "s": round(t + w["s"], 3), "e": round(t + w["e"], 3), "ch": n} for w in words]
    wavs.append(wav)
    t += d
    if n < len(chapters):
        sil = f"{P}/sil.wav"
        sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", str(a.pause), sil)
        wavs.append(sil); t += a.pause
lst = f"{P}/list.txt"
open(lst, "w").write("".join(f"file '{os.path.abspath(w)}'\n" for w in wavs))
sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "48000", f"{a.out}/voice.wav")
sh("ffmpeg", "-v", "error", "-y", "-i", f"{a.out}/voice.wav", "-b:a", "160k", f"{a.out}/voice.mp3")
save_json(W, f"{a.out}/words.json"); save_json(CH, f"{a.out}/chapters.json")
print(f"готово: {len(CH)} глав, {len(W)} слов, {t:.1f} с → {a.out}/voice.mp3 (дай человеку послушать)")
