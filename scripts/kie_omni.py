#!/usr/bin/env python3
"""Говорящий аватар по фото: Google Omni 1.2 на kie.ai (google/gemini-omni-flash-1-2), 1080p.

python3 scripts/kie_omni.py work/avatar/spec.json [имя1,имя2]
spec.json:
{"image": "work/refs/portrait.jpg" или https-ссылка, "aspect_ratio": "9:16" | "16:9",
 "tasks": {"hook": {"line": "Забанили Claude? Окей, сейчас расскажу, что делать.", "duration": 10, "mood": "serious, then calm"}}}
Промпт собирается из шаблона ниже (line, mood); можно дать свой "prompt".
Каждая задача отправляется РОВНО ОДИН РАЗ (журнал ledger.json рядом со spec): повторный запуск только докачивает.
Упавшие (rejected/fail) при повторном запуске отправляются заново. Перегенерировать удачный клип: дай задаче новое имя.
Результат: <папка spec>/results/<имя>.mp4. Цена ориентир: ~$0.5 за 10 с 1080p (смотри цену в кабинете kie.ai перед запуском).
"""
import json, os, sys, time, mimetypes
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need, http_json, multipart

key = need("KIE_AI_API_KEY", "Ключ в кабинете kie.ai → API Key.")
H = {"Authorization": "Bearer " + key}
spec_path = sys.argv[1]
D = os.path.dirname(os.path.abspath(spec_path))
spec = json.load(open(spec_path, encoding="utf-8"))
only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(spec["tasks"])
LP = os.path.join(D, "ledger.json")
L = json.load(open(LP)) if os.path.exists(LP) else {}
save = lambda: json.dump(L, open(LP, "w"), indent=1, ensure_ascii=False)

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
    if "image_url" in L:
        return L["image_url"]
    path = img if os.path.isabs(img) else os.path.join(D, img)  # относительно папки spec.json
    st, body = multipart("https://kieai.redpandaai.co/api/file-stream-upload", {"uploadPath": "long-video-kit", "fileName": os.path.basename(path)},
                         {"file": (os.path.basename(path), open(path, "rb").read(), mimetypes.guess_type(path)[0] or "image/jpeg")}, headers=H)
    r = json.loads(body or b"{}")
    url = (r.get("data") or {}).get("downloadUrl")
    if not url:
        sys.exit(f"Не удалось загрузить фото на kie.ai (HTTP {st}): {str(r)[:300]}")
    L["image_url"] = url; save()
    return url


ar = spec.get("aspect_ratio", "9:16")
for name in only:
    if (L.get(name) or {}).get("state") in ("submitted", "success"):
        continue  # уже отправлена: не платим второй раз (rejected/fail отправятся заново)
    t = spec["tasks"][name]
    prompt = t.get("prompt") or PROMPT.format(ar="vertical 9:16" if ar == "9:16" else "horizontal 16:9",
                                             mood=t.get("mood", "warm, friendly and confident"), line=t["line"])
    body = {"model": "google/gemini-omni-flash-1-2",
            "input": {"prompt": prompt, "first_frame_url": image_url(), "duration": int(t.get("duration", 10)),
                      "aspect_ratio": ar, "resolution": "1080p"}}
    L[name] = {"state": "submitting"}; save()
    r = http_json("https://api.kie.ai/api/v1/jobs/createTask", body, headers=H)
    tid = (r.get("data") or {}).get("taskId")
    L[name] = {"state": "submitted" if tid else "rejected", "taskId": tid, "msg": r.get("msg")}; save()
    print(name, L[name], flush=True)

pending = [n for n in only if (L.get(n) or {}).get("taskId") and L[n]["state"] not in ("success", "fail")]
t0 = time.time()
while pending and time.time() - t0 < 1800:
    time.sleep(20)
    for n in list(pending):
        d = http_json("https://api.kie.ai/api/v1/jobs/recordInfo?taskId=" + L[n]["taskId"], headers=H).get("data") or {}
        if d.get("state") == "success":
            url = json.loads(d["resultJson"])["resultUrls"][0]
            os.makedirs(os.path.join(D, "results"), exist_ok=True)
            out = os.path.join(D, "results", n + ".mp4")
            os.system(f"curl -sSL --max-time 300 -o '{out}' '{url}'")
            L[n].update(state="success", file=out, credits=d.get("creditsConsumed")); pending.remove(n)
            print(n, "готово →", out, flush=True)
        elif d.get("state") == "fail":
            L[n].update(state="fail", msg=d.get("failMsg")); pending.remove(n)
            print(n, "ошибка:", d.get("failMsg"), flush=True)
        save()
print("ждут:", pending or "ничего")
