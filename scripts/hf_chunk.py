"""Воркер Hugging Face Job: рендер одного куска проекта HyperFrames и загрузка в приватный датасет.
Запускается внутри задачи HF (его вызывает scripts/hf_render.py), руками не нужен."""
import argparse, glob, os, re, subprocess, time
from huggingface_hub import HfApi, hf_hub_download

a = argparse.ArgumentParser()
for k in ("repo", "bundle", "start", "end", "out", "prefix", "hfv"):
    a.add_argument("--" + k, required=True)
args = a.parse_args()
t0 = time.time(); tok = os.environ["HF_TOKEN"]; api = HfApi(token=tok)
W = "/tmp/job"; os.makedirs(W, exist_ok=True)
run = lambda cmd, **kw: (print("+", " ".join(cmd), flush=True), subprocess.run(cmd, check=True, **kw))
run(["npm", "i", "-g", "--no-audit", "--no-fund", f"hyperframes@{args.hfv}"])
arc = hf_hub_download(args.repo, args.bundle, repo_type="dataset", local_dir=W, token=tok)
run(["tar", "-xzf", arc, "-C", W])
proj = os.path.join(W, "proj")
ix = os.path.join(proj, "index.html"); h = open(ix, encoding="utf-8").read(); s0, s1 = float(args.start), float(args.end)
def keep(m):  # в куске оставить только видео, которые в него попадают (иначе HyperFrames готовит все видео фильма)
    st = re.search(r'data-start="([0-9.]+)"', m.group(0)); du = re.search(r'data-duration="([0-9.]+)"', m.group(0))
    if not st or not du: return m.group(0)
    b0 = float(st.group(1)); b1 = b0 + float(du.group(1))
    return m.group(0) if (b1 > s0 - 1 and b0 < s1 + 1) else ""
open(ix, "w", encoding="utf-8").write(re.sub(r"<video\b[^>]*>\s*</video>\n?", keep, h))
out = os.path.join(W, args.out)
run(["hyperframes", "render", proj, "--start", args.start, "--end", args.end, "-o", out, "--quiet"])
api.upload_file(path_or_fileobj=out, path_in_repo=f"{args.prefix}/{args.out}", repo_id=args.repo, repo_type="dataset")
print("CHUNK_DONE", args.out, round(time.time() - t0, 1), "s", flush=True)
