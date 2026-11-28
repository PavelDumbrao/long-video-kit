#!/usr/bin/env python3
"""Замена голоса в ролике на голос человека: ElevenLabs speech-to-speech (eleven_multilingual_sts_v2).
Губы и тайминг остаются от исходника, меняется только тембр.

python3 scripts/sts.py in.mp4 -o out.mp4 [--voice ID]
Важно: менять голос у ВСЕЙ дорожки клипа целиком, а не у кусочка (иначе голос «прыгает»).
"""
import argparse, os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need, multipart, sh

p = argparse.ArgumentParser()
p.add_argument("input"); p.add_argument("-o", "--out", required=True); p.add_argument("--voice", default=None)
a = p.parse_args()
key = need("ELEVENLABS_API_KEY")
voice = a.voice or need("ELEVENLABS_VOICE_ID")
tmp = tempfile.mkdtemp()
src = os.path.join(tmp, "src.mp3")
sh("ffmpeg", "-v", "error", "-y", "-i", a.input, "-vn", "-ac", "1", "-ar", "44100", "-b:a", "192k", src)
st, body = multipart(f"https://api.elevenlabs.io/v1/speech-to-speech/{voice}?output_format=mp3_44100_192",
                     {"model_id": "eleven_multilingual_sts_v2", "remove_background_noise": "true",
                      "voice_settings": '{"stability":0.5,"similarity_boost":0.85}'},
                     {"audio": ("src.mp3", open(src, "rb").read(), "audio/mpeg")}, headers={"xi-api-key": key})
if st != 200:
    sys.exit(f"STS HTTP {st}: {body[:400].decode(errors='replace')}")
new = os.path.join(tmp, "new.mp3"); open(new, "wb").write(body)
sh("ffmpeg", "-v", "error", "-y", "-i", a.input, "-i", new, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
   "-shortest", "-movflags", "+faststart", a.out)
print("готово →", a.out)
