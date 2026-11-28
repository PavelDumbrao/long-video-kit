#!/usr/bin/env bash
# Самопроверка шаблонов без ключей: тишина + выдуманные слова → проект → lint HyperFrames. Ничего не рендерит.
set -euo pipefail
cd "$(dirname "$0")"; T=$(mktemp -d)
ffmpeg -v error -f lavfi -i anullsrc=r=48000:cl=mono -t 12 "$T/voice.wav"
python3 - "$T" <<'PY'
import json, sys
T = sys.argv[1]
text = "ИИ-агент пишет сценарий озвучивает голосом и собирает видео . Дальше голос с таймингами и графика по словам без монтажёра".split()
W, t = [], 0.3
for w in text:
    W.append({"w": w, "s": round(t, 2), "e": round(t + 0.4, 2)}); t += 0.5
json.dump(W, open(f"{T}/words.json", "w"), ensure_ascii=False)
json.dump([{"n": 1, "title": "Что умеет агент", "s": 0, "e": 5.8}, {"n": 2, "title": "Как это устроено", "s": 5.8, "e": 12}], open(f"{T}/chapters.json", "w"), ensure_ascii=False)
json.dump({"title": "Проверка шаблона", "voice": "voice.wav", "words": "words.json", "chapters": "chapters.json",
           "scenes": sys.argv[1] + "/scenes.html", "blocks": [{"voice": [1, 2]}]}, open(f"{T}/film.json", "w"), ensure_ascii=False)
PY
cp long/scenes/example.html "$T/scenes.html"
python3 long/build_long.py "$T/film.json"
node_modules/.bin/hyperframes lint "$T/project" && echo "ШАБЛОН OK: $T/project"
