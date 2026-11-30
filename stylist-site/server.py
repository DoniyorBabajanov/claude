#!/usr/bin/env python3
"""Сервер сайта «Персональный имидж».

Раздаёт статические файлы и проксирует генерацию 3D-модели по фото в Meshy
(через meshy-cli). Ключ Meshy в коде не хранится: CLI берёт его из
переменной MESHY_API_KEY или из сохранённого входа (`meshy auth login`).

Запуск:  python3 server.py            (порт 8765)
         PORT=9000 python3 server.py
"""
import base64
import json
import os
import re
import subprocess
import threading
import time
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UPLOADS = ROOT / "uploads"
MODELS = ROOT / "models"
UPLOADS.mkdir(exist_ok=True)
MODELS.mkdir(exist_ok=True)

PORT = int(os.environ.get("PORT", "8765"))
# Защита от случайных трат: сколько генераций сервер запустит за один запуск.
MAX_GENERATIONS = int(os.environ.get("MAX_GENERATIONS", "3"))
MAX_UPLOAD = 12 * 1024 * 1024

MESHY = os.environ.get("MESHY_CMD", "npm exec --yes --package=meshy-cli@0.4.0 -- meshy").split()
COMMON = ["--output-schema", "v1", "--format", "json", "--no-update-check"]

_env = dict(os.environ)
_env.setdefault("NODE_USE_ENV_PROXY", "1")
if Path("/root/.ccr/ca-bundle.crt").exists():
    _env.setdefault("NODE_EXTRA_CA_CERTS", "/root/.ccr/ca-bundle.crt")

_lock = threading.Lock()
_generations = 0
# job_id -> {"task": meshy task id, "status": ..., "progress": int, "model": url, "error": str}
JOBS: dict[str, dict] = {}
JOBS_FILE = MODELS / "jobs.json"
if JOBS_FILE.exists():
    try:
        JOBS.update(json.loads(JOBS_FILE.read_text("utf-8")))
    except Exception:
        pass


def _save_jobs():
    JOBS_FILE.write_text(json.dumps(JOBS, ensure_ascii=False, indent=1), "utf-8")


def meshy(*args, timeout=120):
    """Запускает meshy-cli и возвращает разобранный JSON-ответ."""
    p = subprocess.run(MESHY + list(args) + COMMON, capture_output=True, text=True,
                       timeout=timeout, env=_env, cwd=str(ROOT))
    out = p.stdout.strip()
    start = out.find("{")
    try:
        data = json.loads(out[start:]) if start >= 0 else {}
    except json.JSONDecodeError:
        data = {}
    if not data.get("ok"):
        err = (data.get("error") or {}).get("message") or p.stderr.strip()[-300:] or "meshy error"
        raise RuntimeError(err)
    return data["result"]


def _find(obj, key):
    """Ищет поле по имени на любой глубине."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = _find(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _find(v, key)
            if r is not None:
                return r
    return None


def start_generation(photo: Path, texture_prompt: str) -> str:
    args = ["image-to-3d", "create", "--image-url", str(photo),
            "--model-type", "standard", "--should-texture", "true",
            "--enable-pbr", "true", "--texture-resolution", "2k",
            "--pose-mode", "a-pose", "--target-formats", "glb", "--async"]
    if texture_prompt:
        args += ["--texture-prompt", texture_prompt[:600]]
    res = meshy(*args)
    task = _find(res, "task_id") or _find(res, "id")
    if not task:
        raise RuntimeError("Meshy не вернул id задачи")
    return str(task)


def poll_job(job_id: str):
    job = JOBS[job_id]
    while job["status"] not in ("SUCCEEDED", "FAILED", "CANCELED", "ERROR"):
        time.sleep(8)
        try:
            res = meshy("image-to-3d", "get", job["task"])
            status = str(_find(res, "status") or "").upper()
            job["progress"] = int(_find(res, "progress") or job.get("progress", 0))
            if status:
                job["status"] = status
        except Exception as e:  # сеть моргнула — пробуем ещё
            job["note"] = str(e)[:200]
            continue
        if job["status"] == "SUCCEEDED":
            out = MODELS / f"{job_id}.glb"
            prev = MODELS / f"{job_id}.png"
            try:
                meshy("download", "--resource", "image-to-3d", "--task-id", job["task"],
                      "--asset", "model.glb", "--output", str(out), "--overwrite", timeout=600)
                job["model"] = f"models/{out.name}"
                try:
                    meshy("download", "--resource", "image-to-3d", "--task-id", job["task"],
                          "--asset", "thumbnail.primary", "--output", str(prev), "--overwrite")
                    job["preview"] = f"models/{prev.name}"
                except Exception:
                    pass
                job["credits"] = _find(res, "consumed_credits")
            except Exception as e:
                job["status"] = "ERROR"
                job["error"] = f"Модель готова, но не скачалась: {e}"
        elif job["status"] in ("FAILED", "CANCELED"):
            job["error"] = str(_find(res, "message") or "Meshy не смог построить модель")
        _save_jobs()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            return self._json(200, {"generation": True, "left": MAX_GENERATIONS - _generations})
        m = re.fullmatch(r"/api/model/([a-f0-9]{32})", self.path)
        if m:
            job = JOBS.get(m.group(1))
            return self._json(200 if job else 404, job or {"error": "нет такой задачи"})
        if self.path.startswith(("/uploads/", "/server.py", "/.git")):
            return self._json(403, {"error": "forbidden"})
        return super().do_GET()

    def do_POST(self):
        global _generations
        if self.path != "/api/model":
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_UPLOAD * 2:
            return self._json(413, {"error": "Фото слишком большое (до 12 МБ)"})
        try:
            data = json.loads(self.rfile.read(length))
            m = re.match(r"data:image/(jpeg|png);base64,(.+)", data.get("photo", ""), re.S)
            if not m:
                return self._json(400, {"error": "Нужно фото в формате JPG или PNG"})
            raw = base64.b64decode(m.group(2))
            if len(raw) > MAX_UPLOAD:
                return self._json(413, {"error": "Фото слишком большое (до 12 МБ)"})
        except Exception:
            return self._json(400, {"error": "Неверный запрос"})
        with _lock:
            if _generations >= MAX_GENERATIONS:
                return self._json(429, {"error": "Лимит генераций на этот запуск исчерпан"})
            _generations += 1
        job_id = uuid.uuid4().hex
        photo = UPLOADS / f"{job_id}.{'jpg' if m.group(1) == 'jpeg' else 'png'}"
        photo.write_bytes(raw)
        try:
            task = start_generation(photo, str(data.get("outfit", "")))
        except Exception as e:
            with _lock:
                _generations -= 1
            return self._json(502, {"error": f"Meshy: {e}"})
        JOBS[job_id] = {"task": task, "status": "PENDING", "progress": 0, "created": time.time()}
        _save_jobs()
        threading.Thread(target=poll_job, args=(job_id,), daemon=True).start()
        return self._json(202, {"job": job_id})


if __name__ == "__main__":
    for jid, j in JOBS.items():  # досматриваем задачи, начатые до перезапуска
        if j.get("status") not in ("SUCCEEDED", "FAILED", "CANCELED", "ERROR"):
            threading.Thread(target=poll_job, args=(jid,), daemon=True).start()
    print(f"Сайт: http://localhost:{PORT}  (генераций доступно: {MAX_GENERATIONS})")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
