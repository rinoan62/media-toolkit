"""Hàng đợi tác vụ nền: mỗi loại có một worker nên chạy tuần tự."""
import queue
import threading
import uuid

JOBS = {}
_queues = {}
_lock = threading.Lock()


def _worker(q):
    while True:
        job, fn = q.get()
        job["status"] = "running"
        try:
            fn(job)
            job["status"] = "done"
            job["progress"] = 100
        except Exception as e:
            job["status"] = "error"
            job["message"] = str(e)


def submit(kind, label, fn):
    job = {"id": uuid.uuid4().hex[:10], "kind": kind, "label": label,
           "status": "queued", "progress": 0, "message": "", "files": []}
    with _lock:
        JOBS[job["id"]] = job
        if kind not in _queues:
            _queues[kind] = queue.Queue()
            threading.Thread(target=_worker, args=(_queues[kind],), daemon=True).start()
    _queues[kind].put((job, fn))
    return job
