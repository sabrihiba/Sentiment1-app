"""Ajout et retrait de documents par l'API utilisée par Streamlit."""
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.rag_router import router
from rag import ingest


class FauxIndex:
    def __init__(self):
        self.ids = []

    def get(self):
        return {"ids": self.ids.copy()}

    def delete(self, ids):
        self.ids = [i for i in self.ids if i not in ids]

    def count(self):
        return len(self.ids)


def test_corpus_documents_et_roles(tmp_path, monkeypatch):
    (tmp_path / "TP7_cours.md").write_text("# Le cours\n\nUn passage.", encoding="utf-8")
    monkeypatch.setattr(ingest, "CORPUS_DIR", tmp_path)
    col = FauxIndex()

    def ingerer(*, corpus_dir, col, emb):
        col.ids = [f.name for f in corpus_dir.glob("*.md")]
        return {nom: {"chunks": 1} for nom in col.ids}

    monkeypatch.setattr(ingest, "ingerer", ingerer)
    app = FastAPI()
    app.include_router(router)
    app.state.api_keys = {"admin-secret-key-123": "admin", "client-secret-key-123": "client"}
    app.state.rag = SimpleNamespace(retriever=SimpleNamespace(col=col, emb=object()))
    client = TestClient(app)
    admin = {"X-API-Key": "admin-secret-key-123"}
    client_key = {"X-API-Key": "client-secret-key-123"}
    doc = {"fichier": "TP8_notes.md", "contenu": "# Notes\n\nPremier contenu."}

    assert client.post("/v1/rag/documents", json=doc).status_code == 401
    assert client.post("/v1/rag/documents", json=doc, headers=client_key).status_code == 403
    assert client.post("/v1/rag/documents", json={**doc, "fichier": "../secret.md"}, headers=admin).status_code == 422

    ajout = client.post("/v1/rag/documents", json=doc, headers=admin)
    assert ajout.status_code == 200 and ajout.json()["total"] == 2
    assert (tmp_path / doc["fichier"]).read_text(encoding="utf-8") == doc["contenu"]
    assert client.post("/v1/rag/documents", json=doc, headers=admin).status_code == 409
    assert client.post("/v1/rag/documents", json={**doc, "contenu": "# Notes\n\nRemplacement.", "remplacer": True}, headers=admin).status_code == 200
    assert "Remplacement" in (tmp_path / doc["fichier"]).read_text(encoding="utf-8")
    assert len(client.get("/v1/rag/documents").json()["documents"]) == 2

    assert client.delete("/v1/rag/documents/TP8_notes.md", headers=client_key).status_code == 403
    retrait = client.delete("/v1/rag/documents/TP8_notes.md", headers=admin)
    assert retrait.status_code == 200 and retrait.json()["total"] == 1
    assert not (tmp_path / doc["fichier"]).exists()
    assert client.delete("/v1/rag/documents/TP7_cours.md", headers=admin).status_code == 422
