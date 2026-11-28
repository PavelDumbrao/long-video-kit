#!/usr/bin/env python3
"""Говорящий аватар по фото: Google Omni (Omni 1.2) через выбранный сервис.

python3 scripts/omni.py work/avatar/spec.json [имя1,имя2] [--provider yiciyuang|scapi|kie]

Сервисы (цена за 10 с, ориентир на ноябрь 2026):
  yiciyuang (по умолчанию) omni-fast-no-water   ~0,75 ¥  720p, без значка генератора  ключ YICIYUANG_API_KEY
  scapi                    video_omni_flash_1.2 ~2 ¥     1080p                         ключ SCAPI_KEY
  kie                      gemini-omni-flash-1-2 ~0,5 $  1080p, оплата картой           ключ KIE_AI_API_KEY
Сервис можно задать и в spec.json полем "provider" (флаг важнее).

spec.json:
{"image": "../refs/portrait.jpg" (путь от папки spec.json) или https-ссылка, "aspect_ratio": "16:9" | "9:16",
 "tasks": {"hook": {"line": "Забанили Claude? Окей, сейчас расскажу, что делать.", "duration": 10, "mood": "serious, then calm"}}}
Промпт собирается из шаблона ниже (line, mood); можно дать свой "prompt".

Фото: локальный файл для yiciyuang и scapi выкладывается на uguu.se (удаляется через 3 часа), для kie на хранилище kie.ai.
Сервисы принимают фото только по публичной ссылке. Скажи человеку об этом до запуска.
Каждая задача отправляется РОВНО ОДИН РАЗ (журнал ledger_<сервис>.json рядом со spec): повторный запуск только докачивает,
упавшие отправляются заново. Перегенерировать удачный клип: новое имя задачи. Деньги списываются при отправке.
Результат: <папка spec>/results/<имя>.mp4. Сразу проверь ffprobe: ориентация и длина.
"""
import argparse, json, mimetypes, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need, http_json, multipart

p = argparse.ArgumentParser()
p.add_argument("spec"); p.add_argument("names", nargs="?", default=None)
p.add_argument("--provider", default=None, choices=["yiciyuang", "scapi", "kie"])
a = p.parse_args()
D = os.path.dirname(os.path.abspath(a.spec))
spec = json.load(open(a.spec, encoding="utf-8"))
prov = a.provider or spec.get("provider", "yiciyuang")
only = a.names.split(",") if a.names else list(spec["tasks"])
LP = os.path.join(D, f"ledger_{prov}.json")
L = json.load(open(LP)) if os.path.exists(LP) else {}
save = lambda: json.dump(L, open(LP, "w"), indent=1, ensure_ascii=False)
ar = spec.get("aspect_ratio", "9:16")

KEY = {"yiciyuang": ("YICIYUANG_API_KEY", "Ключ в кабинете newapi.yiciyuang.com → Токены."),
       "scapi": ("SCAPI_KEY", "Ключ в кабинете api.scapi.net."),
       "kie": ("KIE_AI_API_KEY", "Ключ в кабинете kie.ai → API Key.")}[prov]
key = need(*KEY)

PROMPT = ("Use the image as the first frame. In a single continuous shot, no scene cuts, {ar}, the camera remains static, no zoom. "
          "The person stays in the same place, same clothes, same framing and the same light as in the photo, and keeps the exact face from the photo. "
          "The person talks to the camera in Russian, {mood}, explaining with natural hand gestures at chest level on key words; small head movements and blinks. "
          "Speaks briskly, at an energetic pace. Says in Russian: {line} "
          "Pronounces every word of the phrase, without skipping any word. Finishes the phrase before the clip ends, then closes the mouth and looks into the lens. "
          "Sound: the voice close to the microphone and quiet room tone only. No music. No subtitles, no captions, no on-screen text, no logos. No new people appear.")


def image_url():
    img = spec["image"]
    if img.startswith("http"):
        return img
    if L.get("image_url"):
        return L["image_url"]
    path = img if os.path.isabs(img) else os.path.join(D, img)
    data = open(path, "rb").read(); fn = os.path.basename(path); mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    if prov == "kie":
        st, body = multipart("https://kieai.redpandaai.co/api/file-stream-upload", {"uploadPath": "long-video-kit", "fileName": fn},
                             {"file": (fn, data, mime)}, headers={"Authorization": "Bearer " + key})
        url = (json.loads(body or b"{}").get("data") or {}).get("downloadUrl")
    else:
        st, body = multipart("https://uguu.se/upload", {}, {"files[]": (fn, data, mime)})
        j = json.loads(body or b"{}")
        url = j["files"][0]["url"] if j.get("success") else None
    if not url:
        sys.exit(f"Не удалось выложить фото (HTTP {st}): {body[:300]!r}")
    L["image_url"] = url; save()
    return url


def submit(t, prompt):
    dur = int(t.get("duration", 10))
    if prov == "yiciyuang":
        body = {"model": "omni-fast-no-water", "prompt": prompt, "images": [image_url()], "duration": dur,
                "size": "1280x720" if ar == "16:9" else "720x1280"}
        r = http_json("https://api.yiciyuang.com/v1/videos", body, headers={"Authorization": "Bearer " + key})
        return r.get("id") or r.get("task_id"), r
    if prov == "scapi":
        body = {"prompt": prompt, "media": [image_url()], "resolution": "1080", "ratio": "1" if ar == "16:9" else "2", "duration": str(dur)}
        r = http_json("https://api.scapi.net/api/async/video_omni_flash_1.2", body, headers={"Authorization": key})
        d = r.get("data")
        return (d.get("id") if isinstance(d, dict) else d), r
    body = {"model": "google/gemini-omni-flash-1-2", "input": {"prompt": prompt, "first_frame_url": image_url(), "duration": dur,
                                                                "aspect_ratio": ar, "resolution": "1080p"}}
    r = http_json("https://api.kie.ai/api/v1/jobs/createTask", body, headers={"Authorization": "Bearer " + key})
    return (r.get("data") or {}).get("taskId"), r


def mp4_urls(o, acc):
    if isinstance(o, dict):
        [mp4_urls(v, acc) for v in o.values()]
    elif isinstance(o, list):
        [mp4_urls(v, acc) for v in o]
    elif isinstance(o, str):
        acc += re.findall(r"https?://[^\s\"']+\.mp4[^\s\"']*", o)
    return acc


def poll(tid):
    """→ ("wait"|"fail"|"done", url_or_msg, headers_for_download)"""
    if prov == "yiciyuang":
        j = http_json(f"https://api.yiciyuang.com/v1/videos/{tid}", headers={"Authorization": "Bearer " + key})
        st = j.get("status")
        if st == "completed":
            return "done", f"https://api.yiciyuang.com/v1/videos/{tid}/content", {"Authorization": "Bearer " + key}
        return ("fail", json.dumps(j, ensure_ascii=False)[:300], None) if st in ("failed", "cancelled", "error") else ("wait", st, None)
    if prov == "scapi":
        j = http_json(f"https://api.scapi.net/api/async/detail?id={tid}", headers={"Authorization": key})
        d = j.get("data") if isinstance(j.get("data"), dict) else {}
        st = str(d.get("status"))
        if st == "2":
            u = mp4_urls(d, [])
            return ("done", u[0], {}) if u else ("fail", "готово, но ссылки на mp4 нет: " + json.dumps(d, ensure_ascii=False)[:300], None)
        return ("fail", str(d.get("message") or j.get("msg")), None) if st in ("3", "-1") else ("wait", st, None)
    d = http_json("https://api.kie.ai/api/v1/jobs/recordInfo?taskId=" + tid, headers={"Authorization": "Bearer " + key}).get("data") or {}
    if d.get("state") == "success":
        return "done", json.loads(d["resultJson"])["resultUrls"][0], {}
    return ("fail", d.get("failMsg"), None) if d.get("state") == "fail" else ("wait", d.get("state"), None)


print(f"сервис: {prov}")
for name in only:
    if (L.get(name) or {}).get("state") in ("submitted", "success"):
        continue
    t = spec["tasks"][name]
    prompt = t.get("prompt") or PROMPT.format(ar="vertical 9:16" if ar == "9:16" else "horizontal 16:9",
                                             mood=t.get("mood", "warm, friendly and confident"), line=t["line"])
    L[name] = {"state": "submitting"}; save()
    tid, r = submit(t, prompt)
    L[name] = {"state": "submitted" if tid else "rejected", "taskId": tid, "answer": None if tid else r}; save()
    print(name, "отправлена" if tid else f"отказ: {json.dumps(r, ensure_ascii=False)[:300]}", flush=True)

pending = [n for n in only if (L.get(n) or {}).get("state") == "submitted"]
t0 = time.time()
while pending and time.time() - t0 < 1800:
    time.sleep(20)
    for n in list(pending):
        st, info, hdr = poll(L[n]["taskId"])
        if st == "done":
            os.makedirs(os.path.join(D, "results"), exist_ok=True)
            out = os.path.join(D, "results", n + ".mp4")
            req = urllib.request.Request(info, headers={"User-Agent": "Mozilla/5.0", **(hdr or {})})
            with urllib.request.urlopen(req, timeout=300) as resp, open(out, "wb") as f:
                f.write(resp.read())
            L[n].update(state="success", file=out); pending.remove(n)
            print(n, "готово →", out, flush=True)
        elif st == "fail":
            L[n].update(state="fail", msg=info); pending.remove(n)
            print(n, "ошибка:", info, flush=True)
        save()
print("ждут:", pending or "ничего")
