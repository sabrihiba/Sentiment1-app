"""Routes /v1/rag : poser une question, réingérer, consulter l'état de l'index."""
from __future__ import annotations

from threading import RLock
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from api.securite import Role, exiger
from rag import corpus
from rag.schemas import RagAnswer

router = APIRouter(prefix="/v1/rag", tags=["rag"])
_index_lock = RLock()


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    k: int = Field(default=4, ge=1, le=10)
    tp: str | None = Field(default=None, pattern=r"^TP\d+$")


class AskResponse(BaseModel):
    answer: RagAnswer
    sources: list[dict]
    llm_appele: bool
    citations_rejetees: int = 0
    latence_s: float | None = None


class DocumentRequest(BaseModel):
    fichier: str = Field(min_length=4, max_length=120)
    contenu: str = Field(min_length=1, max_length=1_000_000)
    remplacer: bool = False


@router.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, request: Request) -> AskResponse:
    rag = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    with _index_lock:
        r = rag.ask(req.question, k=req.k, tp=req.tp)
    sources = [{"source": h["source"], "section": h["section"], "score": round(h["score"], 2)} for h in r["hits"]]
    return AskResponse(answer=r["answer"], sources=sources, llm_appele=r["llm_appele"], citations_rejetees=r.get("citations_rejetees", 0), latence_s=r.get("latence_s"))


@router.post("/ingest")
def ingest(request: Request, _role: Annotated[Role, Depends(exiger("admin"))]) -> dict:
    rag = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    from rag.ingest import ingerer
    with _index_lock:
        bilan = ingerer(col=rag.retriever.col, emb=rag.retriever.emb)
    return {"fichiers": bilan, "total": rag.retriever.col.count()}


@router.get("/documents")
def documents(request: Request) -> dict:
    if getattr(request.app.state, "rag", None) is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    return {"documents": corpus.lister()}


@router.get("/eval/recherche")
def evaluer_recherche(request: Request, _role: Annotated[Role, Depends(exiger("admin"))]) -> dict:
    rag = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    from rag.eval import charger
    from rag.eval import evaluer_recherche as calculer
    from rag.generate import SEUIL_PERTINENCE

    with _index_lock:
        metriques = calculer(rag.retriever, charger())
    return {**metriques, "seuil": SEUIL_PERTINENCE}


@router.post("/documents")
def ajouter_document(
    doc: DocumentRequest, request: Request, _role: Annotated[Role, Depends(exiger("admin"))]
) -> dict:
    rag = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    try:
        with _index_lock:
            return corpus.enregistrer(rag, doc.fichier, doc.contenu, doc.remplacer)
    except FileExistsError:
        raise HTTPException(status_code=409, detail="Ce document existe déjà. Cochez Remplacer.") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.delete("/documents/{nom}")
def retirer_document(
    nom: str, request: Request, _role: Annotated[Role, Depends(exiger("admin"))]
) -> dict:
    rag = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    try:
        with _index_lock:
            return corpus.retirer(rag, nom)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Document introuvable.") from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get("/stats")
def stats(request: Request) -> dict:
    rag = getattr(request.app.state, "rag", None)
    if rag is None:
        raise HTTPException(status_code=503, detail="RAG non initialisé")
    col = rag.retriever.col
    return {"collection": col.name, "chunks": col.count(), "modele_llm": rag.llm.config.model,
            "local": rag.llm.config.is_local}
