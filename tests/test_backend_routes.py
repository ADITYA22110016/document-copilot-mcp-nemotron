"""Integration test for the FastAPI REST endpoints.

Unlike test_streaming_agent.py, this one is deliberately a real integration
test: it goes through the actual lifespan, which spawns a real mcp_server
subprocess and loads the real local embedding model — matching how the
Streamlit app and the manual smoke tests were verified. Kept to a single
TestClient context so only one subprocess spins up.
"""
from fastapi.testclient import TestClient

from backend.main import app


def test_documents_roundtrip(isolated_backend_env, tmp_path):
    with TestClient(app) as client:
        # Startup seeds a demo doc when the store is empty.
        resp = client.get("/api/documents")
        assert resp.status_code == 200
        seeded = resp.json()["documents"]
        assert len(seeded) == 1

        # Rejects unsupported file types before touching the MCP server.
        resp = client.post("/api/documents", files={"file": ("notes.docx", b"irrelevant", "application/octet-stream")})
        assert resp.status_code == 400

        # Upload + ingest a real file.
        sample = tmp_path / "note.txt"
        sample.write_text("Rockets are powered by chemical propulsion.")
        with open(sample, "rb") as f:
            resp = client.post("/api/documents", files={"file": ("note.txt", f, "text/plain")})
        assert resp.status_code == 200
        assert "note.txt" in resp.json()["message"]

        resp = client.get("/api/documents")
        docs = resp.json()["documents"]
        assert any(d["source"] == "note.txt" for d in docs)

        doc_id = next(d["doc_id"] for d in docs if d["source"] == "note.txt")
        resp = client.delete(f"/api/documents/{doc_id}")
        assert resp.status_code == 200

        resp = client.get("/api/documents")
        sources = [d["source"] for d in resp.json()["documents"]]
        assert "note.txt" not in sources


def test_health(isolated_backend_env):
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
