#!/usr/bin/env python3
"""Рендер длинного ролика HyperFrames кусками параллельно на Hugging Face Jobs (нужен аккаунт HF с оплатой Jobs, обычно PRO).

python3 scripts/hf_render.py work/project --out work/raw.mp4 [--chunk-sec 30] [--flavor cpu-upgrade] [--only 3,7]
Что делает: упаковывает папку проекта → приватный датасет <твой_ник>/long-video-kit-renders → N задач HF Jobs
(образ с Node и Chrome, ставит ffmpeg и hyperframes) → скачивает куски → склеивает (видео без перекодирования, звук по точной длине).
Стоимость: центы (cpu-upgrade считается поминутно). Упавший кусок перезапускается до 3 раз.
Если HF Jobs недоступны: рендер локально `npx hyperframes render work/project -o work/raw.mp4` (дольше, но работает).
"""
import argparse, json, os, re, shlex, subprocess, sys, tarfile, time
sys.path.insert(0, os.path.dirname(__file__))
from kitlib import need
from huggingface_hub import HfApi, hf_hub_download

p = argparse.ArgumentParser()
p.add_argument("project"); p.add_argument("--out", required=True)
p.add_argument("--chunk-sec", type=float, default=30); p.add_argument("--fps", type=int, default=30)
p.add_argument("--repo", default=None); p.add_argument("--image", default="mcr.microsoft.com/playwright:v1.49.1-noble")
p.add_argument("--flavor", default="cpu-upgrade"); p.add_argument("--timeout", type=int, default=2400)
p.add_argument("--hyperframes", default=None, help="версия hyperframes (по умолчанию из templates/package.json)")
p.add_argument("--only", default=None, help="перерендерить только эти куски (с --resume)")
p.add_argument("--resume", default=None, help="id прошлого прогона (папка hf_<id> рядом с --out): перерендер кусков --only, остальные берутся из него")
a = p.parse_args()
tok = need("HF_TOKEN", "Токен Hugging Face с правом write: Settings → Access Tokens.")
api = HfApi(token=tok)
repo = a.repo or f"{api.whoami()['name']}/long-video-kit-renders"
hfv = a.hyperframes or json.load(open(os.path.join(os.path.dirname(__file__), "..", "templates", "package.json")))["dependencies"]["hyperframes"].lstrip("^~")
run_id = a.resume or time.strftime("r%m%d%H%M%S"); W = os.path.join(os.path.dirname(os.path.abspath(a.out)), "hf_" + run_id); os.makedirs(W, exist_ok=True)
if a.only and not a.resume:
    sys.exit("--only работает вместе с --resume <id прошлого прогона> (id печатается в начале и есть в имени папки hf_<id>)")
log = lambda *x: print(time.strftime("%H:%M:%S"), *x, flush=True)

html = open(os.path.join(a.project, "index.html"), encoding="utf-8").read()
D = float(re.search(r'data-duration="([0-9.]+)"', html).group(1))
nfr = int(round(D * a.fps)); n = max(1, int(-(-D // a.chunk_sec)))
bounds = [round(nfr * k / n) / a.fps for k in range(n + 1)]
log(f"прогон {run_id}: {D:.1f} с, {n} кусков по ~{a.chunk_sec:.0f} с, датасет {repo}")

api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
bundle = os.path.join(W, "bundle.tar.gz")
with tarfile.open(bundle, "w:gz") as t:
    t.add(a.project, arcname="proj", filter=lambda ti: None if any(x in ti.name for x in ("/.hyperframes", "/node_modules", "/renders")) else ti)
log("архив", round(os.path.getsize(bundle) / 1e6, 1), "МБ")
api.upload_file(path_or_fileobj=bundle, path_in_repo=f"bundles/{run_id}.tar.gz", repo_id=repo, repo_type="dataset")
api.upload_file(path_or_fileobj=os.path.join(os.path.dirname(__file__), "hf_chunk.py"), path_in_repo=f"bundles/{run_id}_chunk.py", repo_id=repo, repo_type="dataset")


def submit(i):
    argv = ["hf_chunk.py", "--repo", repo, "--bundle", f"bundles/{run_id}.tar.gz", "--start", f"{bounds[i]:.6f}",
            "--end", f"{bounds[i + 1]:.6f}", "--out", f"chunk_{i:02d}.mp4", "--prefix", f"renders/{run_id}", "--hfv", hfv]
    py = ("import os, sys, runpy\nfrom huggingface_hub import hf_hub_download as d\n"
          f"s = d({repo!r}, {('bundles/' + run_id + '_chunk.py')!r}, repo_type='dataset', token=os.environ['HF_TOKEN'])\n"
          f"sys.argv = {argv!r}\nrunpy.run_path(s, run_name='__main__')\n")
    setup = ("apt-get update -qq && apt-get install -y -qq ffmpeg python3-pip >/dev/null && "
             "pip3 install -q --break-system-packages huggingface_hub && python3 -c " + shlex.quote(py))
    j = api.run_job(image=a.image, command=["bash", "-c", setup], secrets={"HF_TOKEN": tok}, flavor=a.flavor, timeout=a.timeout)
    return j.id


todo = [int(x) for x in a.only.split(",")] if a.only else list(range(n))
jobs = {i: submit(i) for i in todo}; tries = {i: 1 for i in todo}
json.dump({"run": run_id, "bounds": bounds, "jobs": jobs}, open(os.path.join(W, "jobs.json"), "w"))
log("задачи отправлены:", len(jobs))
done, t0 = set(), time.time()
while len(done) < len(todo):
    time.sleep(30)
    for i, jid in list(jobs.items()):
        if i in done:
            continue
        st = str(api.inspect_job(job_id=jid).status.stage).upper()
        if "COMPLETED" in st:
            done.add(i); log(f"кусок {i:02d} готов ({len(done)}/{len(todo)})")
        elif any(s in st for s in ("ERROR", "CANCELED", "DELETED")):
            if tries[i] >= 3:
                sys.exit(f"кусок {i:02d} упал 3 раза, задача {jid}: смотри логи на huggingface.co/settings/jobs")
            tries[i] += 1; jobs[i] = submit(i); log(f"кусок {i:02d} {st} → повтор")
    if time.time() - t0 > a.timeout + 900:
        sys.exit("общий таймаут")

files = [hf_hub_download(repo, f"renders/{run_id}/chunk_{i:02d}.mp4", repo_type="dataset", local_dir=W, token=tok, force_download=(str(i) in (a.only or "").split(","))) for i in range(n)]
open(os.path.join(W, "list.txt"), "w").write("".join(f"file '{f}'\n" for f in files))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(W, "list.txt"), "-map", "0:v", "-c", "copy", os.path.join(W, "v.mp4")], check=True)
ins, fl = [], []
for k, f in enumerate(files):
    ins += ["-i", f]
    fl.append(f"[{k}:a]aresample=48000,apad,atrim=0:{bounds[k + 1] - bounds[k]:.6f},asetpts=N/SR/TB[a{k}]")
fl.append("".join(f"[a{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1[a]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[a]", "-c:a", "aac", "-b:a", "192k", os.path.join(W, "a.m4a")], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(W, "v.mp4"), "-i", os.path.join(W, "a.m4a"), "-map", "0:v", "-map", "1:a", "-c", "copy", "-movflags", "+faststart", a.out], check=True)
log("ГОТОВО", a.out, f"за {round(time.time() - t0)} с")
