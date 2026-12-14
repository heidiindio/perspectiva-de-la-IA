"""Cliente minimo de la API REST de AgentOS (FastAPI) + endpoints de auth propios."""
import os
import requests

BASE = os.getenv("AGENTOS_URL", "http://localhost:7777")
AGENT_ID = "asistente-rag"
TIMEOUT = 120


class ApiError(Exception):
    pass


def _check(r):
    if r.status_code >= 400:
        try:
            msg = r.json().get("detail", r.text)
        except Exception:
            msg = r.text
        raise ApiError(f"{r.status_code}: {msg}")
    return r


class Api:
    def __init__(self, token: str | None = None, user_id: str | None = None):
        self.token, self.user_id = token, user_id

    @property
    def h(self):
        return {"Authorization": f"Bearer {self.token}"}

    # ---------- auth ----------
    @staticmethod
    def register(u, p):
        return _check(requests.post(f"{BASE}/auth/register", json={"username": u, "password": p}, timeout=30)).json()

    @staticmethod
    def login(u, p):
        return _check(requests.post(f"{BASE}/auth/login", json={"username": u, "password": p}, timeout=30)).json()

    # ---------- sesiones ----------
    def list_sessions(self):
        r = _check(requests.get(f"{BASE}/sessions", headers=self.h, timeout=TIMEOUT,
                                params={"type": "agent", "user_id": self.user_id, "sort_by": "updated_at",
                                        "sort_order": "desc", "limit": 100}))
        return r.json().get("data", [])

    def create_session(self, name="Nueva conversacion"):
        r = _check(requests.post(f"{BASE}/sessions", headers=self.h, params={"type": "agent"}, timeout=TIMEOUT,
                                 json={"agent_id": AGENT_ID, "user_id": self.user_id, "session_name": name}))
        return r.json()

    def rename_session(self, sid, name):
        return _check(requests.post(f"{BASE}/sessions/{sid}/rename", headers=self.h, timeout=TIMEOUT,
                                    params={"type": "agent", "user_id": self.user_id},
                                    json={"session_name": name})).json()

    def delete_session(self, sid):
        _check(requests.delete(f"{BASE}/sessions/{sid}", headers=self.h, timeout=TIMEOUT,
                               params={"user_id": self.user_id}))

    def history(self, sid):
        r = _check(requests.get(f"{BASE}/sessions/{sid}/runs", headers=self.h, timeout=TIMEOUT,
                                params={"type": "agent", "user_id": self.user_id})).json()
        runs = r if isinstance(r, list) else r.get("data", [])
        msgs = []
        for run in runs:
            msgs.append(("user", run.get("run_input") or ""))
            msgs.append(("assistant", run.get("content") or ""))
        return msgs

    # ---------- runs ----------
    def run(self, sid, message):
        r = _check(requests.post(f"{BASE}/agents/{AGENT_ID}/runs", headers=self.h, timeout=TIMEOUT,
                                 data={"message": message, "stream": "false",
                                       "session_id": sid, "user_id": self.user_id}))
        return r.json()

    # ---------- conocimiento (base vectorial) ----------
    def upload(self, file, name, chunker, chunk_size, overlap):
        files = {"file": (file.name, file.getvalue(), file.type or "application/octet-stream")}
        data = {"name": name, "chunker": chunker, "chunk_size": str(chunk_size), "chunk_overlap": str(overlap)}
        return _check(requests.post(f"{BASE}/knowledge/content", headers=self.h, files=files, data=data,
                                    timeout=TIMEOUT)).json()

    def contents(self):
        return _check(requests.get(f"{BASE}/knowledge/content", headers=self.h, timeout=TIMEOUT)).json().get("data", [])

    def content_status(self, cid):
        return _check(requests.get(f"{BASE}/knowledge/content/{cid}/status", headers=self.h, timeout=TIMEOUT)).json()

    def delete_content(self, cid):
        _check(requests.delete(f"{BASE}/knowledge/content/{cid}", headers=self.h, timeout=TIMEOUT))

    def search(self, query, k=4):
        return _check(requests.post(f"{BASE}/knowledge/search", headers=self.h, timeout=TIMEOUT,
                                    json={"query": query, "max_results": k})).json().get("data", [])
