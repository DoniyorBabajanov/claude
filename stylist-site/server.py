#!/usr/bin/env python3
"""Сервер сайта «Персональный имидж».

Раздаёт статические файлы и строит 3D-модель по фото через Meshy.

Ключ Meshy в коде не хранится. Сервер ищет его так:
  1. переменная окружения MESHY_API_KEY — прямые запросы к API Meshy
     (так работает хостинг, например Render);
  2. иначе meshy-cli с сохранённым входом (`npx meshy-cli@0.4.0 auth login`) —
     удобно на своём компьютере.

Настройки (переменные окружения):
  PORT            порт (по умолчанию 8765; Render задаёт сам)
  MESHY_API_KEY   ключ Meshy (msy_...)
  DAILY_LIMIT     сколько моделей можно построить за сутки (по умолчанию 5)
  ACCESS_CODE     если задан, кнопка «Построить 3D» просит этот код
"""
import base64
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UPLOADS = ROOT / "uploads"
MODELS = ROOT / "models"
UPLOADS.mkdir(exist_ok=True)
MODELS.mkdir(exist_ok=True)

PORT = int(os.environ.get("PORT", "8765"))
API_KEY = os.environ.get("MESHY_API_KEY", "").strip()
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", "5"))
ACCESS_CODE = os.environ.get("ACCESS_CODE", "").strip()
MAX_UPLOAD = 12 * 1024 * 1024
API = "https://api.meshy.ai/openapi/v1/image-to-3d"
DONE = ("SUCCEEDED", "FAILED", "CANCELED", "ERROR")

MESHY_CLI = os.environ.get("MESHY_CMD", "npm exec --yes --package=meshy-cli@0.4.0 -- meshy").split()
CLI_COMMON = ["--output-schema", "v1", "--format", "json", "--no-update-check"]
_env = dict(os.environ)
_env.setdefault("NODE_USE_ENV_PROXY", "1")
if Path("/root/.ccr/ca-bundle.crt").exists():
    _env.setdefault("NODE_EXTRA_CA_CERTS", "/root/.ccr/ca-bundle.crt")

_lock = threading.Lock()
STATE_FILE = MODELS / "state.json"
STATE = {"jobs": {}, "day": "", "used": 0}
if STATE_FILE.exists():
    try:
        STATE.update(json.loads(STATE_FILE.read_text("utf-8")))
    except Exception:
        pass
JOBS = STATE["jobs"]


def save_state():
    with _lock:
        STATE_FILE.write_text(json.dumps(STATE, ensure_ascii=False, indent=1), "utf-8")


def left_today():
    today = time.strftime("%Y-%m-%d")
    if STATE["day"] != today:
        STATE["day"], STATE["used"] = today, 0
    return max(0, DAILY_LIMIT - STATE["used"])


# ---------- Meshy: прямой API ----------
def api_call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("message")
        except Exception:
            msg = None
        raise RuntimeError(msg or f"HTTP {e.code}") from None


def download(url, dest: Path):
    with urllib.request.urlopen(url, timeout=300) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)


# ---------- Meshy: meshy-cli (локальный запуск без ключа) ----------
def cli(*args, timeout=180):
    p = subprocess.run(MESHY_CLI + list(args) + CLI_COMMON, capture_output=True, text=True,
                       timeout=timeout, env=_env, cwd=str(ROOT))
    out = p.stdout
    try:
        data = json.loads(out[out.find("{"):]) if "{" in out else {}
    except json.JSONDecodeError:
        data = {}
    if not data.get("ok"):
        raise RuntimeError((data.get("error") or {}).get("message") or p.stderr.strip()[-300:] or "meshy-cli error")
    return data["result"]


def find(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        obj = list(obj.values())
    if isinstance(obj, list):
        for v in obj:
            r = find(v, key)
            if r is not None:
                return r
    return None


# ---------- задачи ----------
def start_task(photo_data_uri: str, photo_path: Path, prompt: str) -> str:
    if API_KEY:
        body = {"image_url": photo_data_uri, "should_texture": True, "enable_pbr": True,
                "pose_mode": "a-pose", "target_formats": ["glb"]}
        if prompt:
            body["texture_prompt"] = prompt[:600]
        res = api_call("POST", API, body)
        task = res.get("result") or res.get("id")
    else:
        args = ["image-to-3d", "create", "--image-url", str(photo_path), "--should-texture", "true",
                "--enable-pbr", "true", "--pose-mode", "a-pose", "--target-formats", "glb", "--async"]
        if prompt:
            args += ["--texture-prompt", prompt[:600]]
        res = cli(*args)
        task = find(res, "task_id") or find(res, "id")
    if not task:
        raise RuntimeError("Meshy не вернул номер задачи")
    return str(task)


def get_task(task: str) -> dict:
    """Статус задачи в одном виде для обоих способов."""
    if API_KEY:
        t = api_call("GET", f"{API}/{task}")
        return {"status": t.get("status", ""), "progress": t.get("progress", 0),
                "glb": (t.get("model_urls") or {}).get("glb"), "thumb": t.get("thumbnail_url"),
                "error": (t.get("task_error") or {}).get("message")}
    t = cli("image-to-3d", "get", task)
    return {"status": str(find(t, "status") or ""), "progress": find(t, "progress") or 0,
            "glb": None, "thumb": None, "error": find(t, "message")}


def fetch_result(task: str, info: dict, job_id: str, job: dict):
    glb, png = MODELS / f"{job_id}.glb", MODELS / f"{job_id}.png"
    if API_KEY:
        download(info["glb"], glb)
        if info.get("thumb"):
            try:
                download(info["thumb"], png)
                job["preview"] = f"models/{png.name}"
            except Exception:
                pass
    else:
        cli("download", "--resource", "image-to-3d", "--task-id", task, "--asset", "model.glb",
            "--output", str(glb), "--overwrite", timeout=600)
    job["model"] = f"models/{glb.name}"


def poll_job(job_id: str):
    job = JOBS[job_id]
    fails = 0
    while job["status"] not in DONE:
        time.sleep(6)
        try:
            info = get_task(job["task"])
            fails = 0
        except Exception as e:
            fails += 1
            job["note"] = str(e)[:200]
            if fails > 20:
                job["status"], job["error"] = "ERROR", "Нет связи с Meshy"
            continue
        job["progress"] = int(info["progress"] or 0)
        status = str(info["status"]).upper()
        if status == "SUCCEEDED":
            try:
                fetch_result(job["task"], info, job_id, job)
                job["status"] = "SUCCEEDED"
            except Exception as e:
                job["status"], job["error"] = "ERROR", f"Модель готова, но не скачалась: {e}"
        elif status in ("FAILED", "CANCELED"):
            job["status"], job["error"] = status, info.get("error") or "Meshy не смог построить модель"
        elif status:
            job["status"] = status
        save_state()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, fmt, *args):  # без фото и лишнего в логах
        if not self.path.startswith("/api/model/"):
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/status":
            return self._json(200, {"generation": bool(API_KEY), "left": left_today(), "code": bool(ACCESS_CODE)})
        m = re.fullmatch(r"/api/model/([a-f0-9]{32})", path)
        if m:
            job = JOBS.get(m.group(1))
            if not job:
                return self._json(404, {"error": "нет такой задачи"})
            return self._json(200, {k: job.get(k) for k in ("status", "progress", "model", "preview", "error")})
        if path.startswith(("/uploads", "/server.py", "/.git", "/models/state.json", "/render.yaml")) or "/." in path:
            return self._json(403, {"error": "forbidden"})
        return super().do_GET()

    def do_HEAD(self):
        if self.path.split("?")[0].startswith(("/uploads", "/server.py", "/.git", "/models/state.json")):
            return self._json(403, {"error": "forbidden"})
        return super().do_HEAD()

    def do_POST(self):
        if self.path != "/api/model":
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_UPLOAD * 2:
            return self._json(413, {"error": "Фото слишком большое (до 12 МБ)"})
        try:
            data = json.loads(self.rfile.read(length))
            uri = data.get("photo", "")
            m = re.match(r"data:image/(jpeg|png);base64,(.+)", uri, re.S)
            if not m:
                return self._json(400, {"error": "Нужно фото в формате JPG или PNG"})
            raw = base64.b64decode(m.group(2))
            if len(raw) > MAX_UPLOAD:
                return self._json(413, {"error": "Фото слишком большое (до 12 МБ)"})
        except Exception:
            return self._json(400, {"error": "Неверный запрос"})
        if ACCESS_CODE and str(data.get("code", "")).strip() != ACCESS_CODE:
            return self._json(403, {"error": "Неверный код доступа"})
        with _lock:
            if left_today() <= 0:
                return self._json(429, {"error": "На сегодня лимит моделей исчерпан, попробуйте завтра"})
            STATE["used"] += 1
        job_id = uuid.uuid4().hex
        photo = UPLOADS / f"{job_id}.{'jpg' if m.group(1) == 'jpeg' else 'png'}"
        photo.write_bytes(raw)
        try:
            task = start_task(uri, photo, str(data.get("outfit", "")))
        except Exception as e:
            with _lock:
                STATE["used"] -= 1
            return self._json(502, {"error": f"Meshy: {e}"})
        finally:
            if API_KEY:
                photo.unlink(missing_ok=True)  # фото уже у Meshy, у себя не храним
        JOBS[job_id] = {"task": task, "status": "PENDING", "progress": 0, "created": time.time()}
        save_state()
        threading.Thread(target=poll_job, args=(job_id,), daemon=True).start()
        return self._json(202, {"job": job_id})


if __name__ == "__main__":
    for jid, j in list(JOBS.items()):  # досматриваем задачи, начатые до перезапуска
        if j.get("status") not in DONE:
            threading.Thread(target=poll_job, args=(jid,), daemon=True).start()
    mode = "API-ключ Meshy" if API_KEY else "meshy-cli (локальный вход)"
    print(f"Сайт: http://localhost:{PORT} · генерация: {mode} · лимит в сутки: {DAILY_LIMIT}"
          + (" · нужен код доступа" if ACCESS_CODE else ""), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
