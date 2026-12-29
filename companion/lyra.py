"""Lyra Companion for local and separately hosted workspaces."""
import json
import os
import time
import queue
import threading
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

API = os.getenv("LYRA_API_URL", "http://127.0.0.1:8000").rstrip("/")
HOSTED = "LYRA_API_URL" in os.environ
OLLAMA = "http://127.0.0.1:11434/api/"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, body=None, token=None, timeout=10, *, public_key=None, method=None):
    headers = {"Content-Type": "application/json"}
    if public_key:
        headers["apikey"] = public_key
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(url, json.dumps(body).encode() if body is not None else None, headers, method=method)
    with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=timeout) as response:
        return json.load(response)


def models():
    return [m["name"] for m in request(OLLAMA + "tags")["models"]
            if "cloud" not in m["name"].lower() and not m.get("remote_model")
            and "completion" in m.get("capabilities", ["completion"])]


def generate(model, job, emit=None):
    info = request(OLLAMA + "show", {"model": model})
    if info.get("remote_model") or info.get("remote_host") or "cloud" in model.lower():
        raise ValueError("Local models only")
    body = {"model": model, "messages": job["messages"], "stream": False,
            "options": {"temperature": 0.15, "num_ctx": 8192, "num_predict": min(900, max(1, int(job.get("budget", 900))))}}
    if "thinking" in info.get("capabilities", []):
        body["think"] = False
    if job["structured"]:
        body["format"] = {"type": "object", "properties": {
            "queries": {"type": "array", "items": {"type": "string"}, "maxItems": 2}
        }, "required": ["queries"]}
        body["options"]["num_predict"] = 150
    if job.get("stream") and emit:
        body["stream"] = True
        req = Request(OLLAMA + "chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        parts, pending, last = [], "", 0
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=235) as response:
            for line in response:
                item = json.loads(line)
                pending += item["message"]["content"]
                if pending and (item.get("done") or time.monotonic() - last >= .12):
                    emit(pending)
                    parts.append(pending)
                    pending, last = "", time.monotonic()
                if item.get("done"):
                    return "".join(parts).strip()
        raise RuntimeError("Incomplete Ollama response")
    return request(OLLAMA + "chat", body, timeout=235)["message"]["content"].strip()


def sign_in(credentials):
    """Only configured remote workspaces use the normal account sign-in."""
    project = os.environ["SUPABASE_URL"].rstrip("/")
    for origin in (API, project):
        url = urlsplit(origin)
        if url.scheme != "https" or not url.hostname or url.username or url.query or url.fragment:
            raise ValueError("Hosted workspaces require HTTPS")
    grant = "refresh_token" if "refresh_token" in credentials else "password"
    return request(project + "/auth/v1/token?grant_type=" + grant, credentials,
                   public_key=os.environ["SUPABASE_ANON_KEY"])


def run(model, stop, updates, credentials=None):
    api = API + "/api/companion/"
    token = None
    expires = 0
    connected = False
    try:
        while not stop.is_set():
            try:
                if HOSTED and time.monotonic() >= expires:
                    session = sign_in(credentials)
                    token = session["access_token"]
                    credentials = {"refresh_token": session["refresh_token"]}
                    expires = time.monotonic() + session["expires_in"] - 300
                if model not in models():
                    updates.put("Model unavailable. Check Ollama.")
                    stop.wait(5)
                    continue
                job = request(api + "poll", {"model": model}, token)
                connected = True
                if not job:
                    updates.put("Mac model connected")
                    stop.wait(3)
                    continue
                updates.put("Working  •  Keep this window open")
                result = queue.Queue()

                def process(task=job, target=result):
                    try:
                        def emit(delta):
                            request(api + "jobs/" + task["id"] + "/chunk", {"text": delta}, token)
                        target.put(generate(model, task, emit))
                    except Exception:
                        target.put("")

                threading.Thread(target=process, daemon=True).start()
                while not stop.is_set():
                    try:
                        text = result.get(timeout=10)
                        if not stop.is_set():
                            request(api + "jobs/" + job["id"], {"text": text}, token)
                        if not text:
                            updates.put("Generation failed. Check Ollama.")
                            stop.wait(5)
                        break
                    except queue.Empty:
                        request(api + "poll", {"model": model, "busy": True}, token)
            except HTTPError as exc:
                if exc.code in (400, 401, 403):
                    updates.put("Check your workspace sign-in." if HOSTED else "Start Lyra in local mode.")
                    return
                updates.put("Service unavailable. Retrying…")
                stop.wait(5)
            except (KeyError, ValueError):
                updates.put("Check your workspace configuration.")
                return
            except OSError:
                updates.put("Start Lyra and Ollama. Retrying…")
                stop.wait(5)
    finally:
        if connected:
            try:
                request(api, token=token, method="DELETE", timeout=2)
            except OSError:
                pass


def main():
    if sys.platform == "darwin" and not HOSTED:
        from workspace import open_workspace
        open_workspace(models, run)
        return

    import webbrowser
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title("Lyra Companion")
    box = ttk.Frame(root, padding=28)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="Lyra", font=("Georgia", 32, "bold")).pack(anchor="w")
    ttk.Label(box, text="Local research engine").pack(anchor="w", pady=(0, 22))
    if HOSTED:
        ttk.Label(box, text=API).pack(anchor="w")
        ttk.Label(box, text="Account email").pack(anchor="w")
        email = ttk.Entry(box, width=36)
        email.pack(fill="x", pady=6)
        ttk.Label(box, text="Password").pack(anchor="w")
        password = ttk.Entry(box, show="•", width=36)
        password.pack(fill="x", pady=6)
    ttk.Label(box, text="Installed Ollama model").pack(anchor="w", pady=(10, 0))
    picker = ttk.Combobox(box, state="readonly")
    picker.pack(fill="x", pady=8)
    status = tk.StringVar()
    updates = queue.Queue()
    stop = threading.Event()
    worker = None

    def refresh():
        try:
            names = models()
        except (OSError, ValueError):
            names = []
        picker["values"] = names
        picker.set(names[0] if names else "")
        status.set("Ready to connect" if names else "Start Ollama and install a chat model, then refresh.")

    def connect():
        nonlocal worker, stop
        if worker and worker.is_alive():
            stop.set()
            status.set("Disconnecting…")
        elif picker.get():
            credentials = None
            if HOSTED:
                credentials = {"email": email.get().strip(), "password": password.get()}
                password.delete(0, tk.END)
            stop = threading.Event()
            worker = threading.Thread(target=run, args=(picker.get(), stop, updates, credentials), daemon=True)
            worker.start()
            status.set("Connecting…")
        else:
            status.set("Choose an installed model.")

    def tick():
        running = worker and worker.is_alive()
        while not updates.empty():
            status.set(updates.get())
        if stop.is_set() and not running:
            status.set("Disconnected")
        button.configure(text="Disconnect" if running else "Connect")
        picker.configure(state="disabled" if running else "readonly")

        reload_button.configure(state="disabled" if running else "normal")
        root.after(250, tick)

    reload_button = ttk.Button(box, text="Refresh models", command=refresh)
    reload_button.pack(anchor="e")
    ttk.Label(box, textvariable=status, wraplength=350).pack(pady=14)
    button = ttk.Button(box, command=connect)
    button.pack(fill="x")
    workspace = os.getenv("LYRA_WEB_URL") if HOSTED else "http://127.0.0.1:3000"
    if workspace and urlsplit(workspace).scheme in ("http", "https"):
        ttk.Button(box, text="Open research workspace", command=lambda: webbrowser.open(workspace)).pack(fill="x", pady=8)
    ttk.Label(box, text="Keep this window open during research.").pack(pady=(15, 0))
    def close():
        stop.set()
        root.withdraw()
        if worker and worker.is_alive():
            worker.join(timeout=2)
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    refresh()
    tick()
    root.mainloop()


if __name__ == "__main__":
    main()
