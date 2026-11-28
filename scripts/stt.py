#!/usr/bin/env python3
"""Распознавание речи со словами и временем: официальный ElevenLabs Scribe (scribe_v2), русский по умолчанию.

python3 scripts/stt.py input.(mp4|mp3|wav|m4a) -o words.json [--lang ru] [--text out.txt]
Зачем: расшифровка зума/эфира, сверка озвучки со сценарием, проверка, что аватар сказал нужные слова.
Выход: [{w,s,e}] (только слова, без пауз).
"""
import argparse, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need, multipart, sh, save_json

p = argparse.ArgumentParser()
p.add_argument("input"); p.add_argument("-o", "--out", required=True)
p.add_argument("--lang", default="ru"); p.add_argument("--model", default="scribe_v2")
p.add_argument("--text", default=None, help="ещё и сплошной текст в файл")
a = p.parse_args()
key = need("ELEVENLABS_API_KEY")

tmp = tempfile.mkdtemp()
mp3 = os.path.join(tmp, "a.mp3")
sh("ffmpeg", "-v", "error", "-y", "-i", a.input, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", mp3)
st, body = multipart("https://api.elevenlabs.io/v1/speech-to-text",
                     {"model_id": a.model, "language_code": a.lang, "timestamps_granularity": "word", "tag_audio_events": "false"},
                     {"file": ("a.mp3", open(mp3, "rb").read(), "audio/mpeg")}, headers={"xi-api-key": key}, timeout=1800)
if st != 200:
    sys.exit(f"STT HTTP {st}: {body[:400].decode(errors='replace')}")
r = json.loads(body)
words = [{"w": w["text"].strip(), "s": round(w["start"], 3), "e": round(w["end"], 3)}
         for w in r.get("words", []) if w.get("type", "word") == "word" and w["text"].strip()]
save_json(words, a.out)
if a.text:
    open(a.text, "w", encoding="utf-8").write(r.get("text", ""))
print(f"{len(words)} слов → {a.out}")
print("начало:", " ".join(w["w"] for w in words[:25]))
