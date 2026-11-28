#!/usr/bin/env python3
"""Вклеить правильное слово голосом в клип аватара (когда модель сказала его не так).
Типичный случай: «ИИ» аватар говорит как «эй-ай» или одно «и».

python3 scripts/fix_word.py work/avatar/cta_final.mp4 --words work/avatar/cta_words.json --find "и" --after "слово" \
    --say "И-И" -o work/avatar/cta_fixed.mp4 [--voice ID] [--pad 0.12]

Что делает: находит в словах клипа слово --find (если задано --after, то первое после этого слова), озвучивает --say
тем же голосом через ElevenLabs, подгоняет длину под место слова (с запасом --pad до соседних слов, не дальше),
вклеивает поверх и сохраняет клип с новым звуком. Видео не перекодируется.
После: python3 scripts/stt.py <новый клип> -o … и послушать. Губы на долю секунды не заметны.
"""
import argparse, base64, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need, http_json, sh, dur, norm

p = argparse.ArgumentParser()
p.add_argument("clip"); p.add_argument("--words", required=True); p.add_argument("--find", required=True)
p.add_argument("--after", default=None); p.add_argument("--say", required=True); p.add_argument("-o", "--out", required=True)
p.add_argument("--voice", default=None); p.add_argument("--pad", type=float, default=0.12)
a = p.parse_args()
key = need("ELEVENLABS_API_KEY"); voice = a.voice or need("ELEVENLABS_VOICE_ID")
W = json.load(open(a.words, encoding="utf-8")); W = W.get("words", W) if isinstance(W, dict) else W
start = 0
if a.after:
    start = next((i + 1 for i, w in enumerate(W) if norm(w["w"]) == norm(a.after)), None)
    if start is None:
        sys.exit(f"нет слова «{a.after}» в {a.words}")
k = next((i for i in range(start, len(W)) if norm(W[i]["w"]) == norm(a.find)), None)
if k is None:
    sys.exit(f"нет слова «{a.find}» после «{a.after}»")
prev_e = W[k - 1]["e"] if k > 0 else 0.0
next_s = W[k + 1]["s"] if k + 1 < len(W) else dur(a.clip)
tmp = tempfile.mkdtemp()
r = http_json(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
              {"text": a.say, "model_id": os.environ.get("ELEVENLABS_MODEL") or "eleven_v4_turbo",
               "voice_settings": {"stability": 0.4, "similarity_boost": 0.85}}, headers={"xi-api-key": key})
open(f"{tmp}/w.mp3", "wb").write(base64.b64decode(r["audio_base64"]))
al = r.get("alignment") or r.get("normalized_alignment")
ws, we = al["character_start_times_seconds"][0], al["character_end_times_seconds"][-1]
nl = max(0.05, we - ws)
# окно: от начала слова (с запасом --pad) и, если нужно, в паузу после него, но не ближе 0,05 с к следующему слову
s0 = max(prev_e + 0.03, W[k]["s"] - a.pad)
s1 = min(next_s - 0.05, max(W[k]["e"] + a.pad, s0 + nl))
L = s1 - s0
tempo = min(2.0, max(0.5, nl / L))
print(f"меняю «{W[k]['w']}» {W[k]['s']:.2f}-{W[k]['e']:.2f} с, окно {s0:.2f}-{s1:.2f} ({L:.2f} с) на «{a.say}»")
print(f"новое слово {nl:.2f} с, темп ×{tempo:.2f}")
# слово без тишины по краям, подогнать по длине, громкость как у клипа
sh("ffmpeg", "-v", "error", "-y", "-ss", f"{ws:.3f}", "-t", f"{nl:.3f}", "-i", f"{tmp}/w.mp3",
   "-af", f"atempo={tempo:.4f},apad,atrim=0:{L:.3f},afade=t=in:d=0.02,afade=t=out:st={max(0, L - 0.03):.3f}:d=0.03",
   "-ar", "44100", "-ac", "1", f"{tmp}/w.wav")
sh("ffmpeg", "-v", "error", "-y", "-i", a.clip, "-vn", "-ar", "44100", "-ac", "1", f"{tmp}/a.wav")
D = dur(f"{tmp}/a.wav")
fc = (f"[0:a]atrim=0:{s0:.3f},afade=t=out:st={max(0, s0 - 0.02):.3f}:d=0.02[a];"
      f"[0:a]atrim={s1:.3f}:{D:.3f},asetpts=N/SR/TB,afade=t=in:d=0.02[c];"
      f"[1:a]loudnorm=I=-16:TP=-1.5[b];[a][b][c]concat=n=3:v=0:a=1,loudnorm=I=-16:TP=-1.5[o]")
sh("ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/a.wav", "-i", f"{tmp}/w.wav", "-filter_complex", fc, "-map", "[o]", f"{tmp}/n.wav")
sh("ffmpeg", "-v", "error", "-y", "-i", a.clip, "-i", f"{tmp}/n.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
   "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", a.out)
print("готово →", a.out, "(проверь: stt.py и послушать)")
