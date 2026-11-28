#!/usr/bin/env python3
"""Проверка машины и ключей. Печатает только «есть / нет» и балансы, сами ключи не выводит.
python3 scripts/check_env.py"""
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import load_env, http_json

load_env()
ok = True
def row(name, good, note=""):
    global ok
    ok = ok and good
    print(("  OK  " if good else "  --  ") + name + (f"  ({note})" if note else ""))

print("Программы:")
for tool, cmd in (("ffmpeg", ["ffmpeg", "-version"]), ("ffprobe", ["ffprobe", "-version"]), ("node", ["node", "-v"]), ("npm", ["npm", "-v"]), ("git", ["git", "--version"])):
    p = shutil.which(tool)
    v = subprocess.run(cmd, capture_output=True, text=True).stdout.splitlines()[0] if p else ""
    row(tool, bool(p), v[:60])
row("python >= 3.10", sys.version_info >= (3, 10), sys.version.split()[0])

print("Ключи в .env (значения не печатаются):")
el = os.environ.get("ELEVENLABS_API_KEY")
row("ELEVENLABS_API_KEY", bool(el))
if el:
    try:
        s = http_json("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": el})
        print(f"        тариф {s.get('tier')}, символов осталось {s.get('character_limit', 0) - s.get('character_count', 0)}")
    except SystemExit as e:
        print("        ключ не принят:", e)
row("ELEVENLABS_VOICE_ID", bool(os.environ.get("ELEVENLABS_VOICE_ID")), "голос для озвучки")
kie = os.environ.get("KIE_AI_API_KEY")
print("Аватар (хватит одного ключа; по умолчанию Yiciyuang):")
for k in ("YICIYUANG_API_KEY", "SCAPI_KEY"):
    print(("  есть " if os.environ.get(k) else "  нет  ") + k)
print(("  есть " if kie else "  нет  ") + "KIE_AI_API_KEY (запасной)")
if kie:
    try:
        c = http_json("https://api.kie.ai/api/v1/chat/credit", headers={"Authorization": "Bearer " + kie})
        print(f"        кредитов kie.ai: {c.get('data')}")
    except SystemExit as e:
        print("        ключ не принят:", e)
print("По желанию (без них всё работает):")
for k, why in (("HF_TOKEN", "ускорение рендера на Hugging Face"),):
    print(("  есть " if os.environ.get(k) else "  нет  ") + k + f"  ({why})")
print("\nИтог:", "всё на месте" if ok else "есть пропуски, см. строки с --")
