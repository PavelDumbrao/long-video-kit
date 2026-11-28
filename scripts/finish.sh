#!/usr/bin/env bash
# Финал: громкость −14 LUFS (стандарт YouTube/Reels), видео без перекодирования, +faststart, плюс лёгкая копия для телефона.
# bash scripts/finish.sh raw.mp4 final.mp4
set -euo pipefail
in="$1"; out="$2"
ffmpeg -v error -y -i "$in" -map 0:v -map 0:a -c:v copy -af loudnorm=I=-14:TP=-1.5:LRA=11 -ar 48000 -c:a aac -b:a 192k -movflags +faststart "$out"
ffmpeg -v error -y -i "$out" -vf "scale=-2:'min(720,ih)'" -c:v libx264 -crf 28 -preset veryfast -c:a aac -b:a 128k -movflags +faststart "${out%.mp4}_phone.mp4"
ffprobe -v error -show_entries format=duration:stream=width,height,codec_name -of compact=p=0 "$out"
echo "готово: $out и ${out%.mp4}_phone.mp4 (лёгкая копия, удобно отправить в мессенджер)"
