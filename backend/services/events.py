"""Server-Sent Events: push live queue/progress updates to every open browser tab."""
import json
import queue as queue_module
import threading

_clients = []
_lock = threading.Lock()

PING_INTERVAL = 25  # seconds


def broadcast(data):
    payload = json.dumps(data)
    with _lock:
        dead = []
        for q in _clients:
            try:
                q.put(payload)
            except Exception:
                dead.append(q)
        for q in dead:
            _clients.remove(q)


def stream(initial_event):
    """Generator for one SSE connection. Sends `initial_event` first, then live events."""
    q = queue_module.Queue()
    with _lock:
        _clients.append(q)
    yield f"data: {json.dumps(initial_event)}\n\n"
    try:
        while True:
            try:
                data = q.get(timeout=PING_INTERVAL)
                yield f"data: {data}\n\n"
            except queue_module.Empty:
                yield f"data: {json.dumps({'type': 'ping'})}\n\n"
    except GeneratorExit:
        with _lock:
            if q in _clients:
                _clients.remove(q)
