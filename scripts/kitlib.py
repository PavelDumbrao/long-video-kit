"""Общие функции набора: ключи из .env, запросы, длительность, нормализация слов.
Ключи читаются из переменных окружения или из файла .env в корне набора. Значения ключей никогда не печатаются."""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_env():
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            m = re.match(r"\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*)", line)
            if m and not os.environ.get(m.group(1)):
                os.environ[m.group(1)] = m.group(2).strip().strip("\"'")


def need(name, hint=""):
    load_env()
    v = os.environ.get(name, "").strip()
    if not v:
        sys.exit(f"Нет {name} в .env. {hint}".strip())
    return v


def http_json(url, body=None, headers=None, method=None, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"} if body is not None else {}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method or ("POST" if data else "GET"))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            sys.exit(f"HTTP {e.code} {url.split('?')[0]}: {e.read()[:400].decode(errors='replace')}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:  # обрыв сети: повторить
            if attempt == 2:
                sys.exit(f"Сеть: {e} ({url.split('?')[0]})")
            time.sleep(5 * (attempt + 1))


def multipart(url, fields, files, headers=None, timeout=600):
    """fields: {name: str}, files: {name: (filename, bytes, mime)} -> (status, bytes)"""
    b = "----kit" + os.urandom(8).hex()
    parts = []
    for k, v in fields.items():
        parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    for k, (fn, data, mime) in files.items():
        parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\nContent-Type: {mime}\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    h = {"Content-Type": f"multipart/form-data; boundary={b}"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=b"".join(parts), headers=h, method="POST")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:  # обрыв сети: повторить
            if attempt == 2:
                return 0, str(e).encode()
            time.sleep(5 * (attempt + 1))


def sh(*a):
    subprocess.run(a, check=True)


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]).decode())


def norm(w):
    return re.sub(r"[«»—–\-.,?!:;…\"'()\s]", "", w.lower()).replace("ё", "е")


def save_json(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
