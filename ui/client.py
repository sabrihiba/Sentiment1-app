"""Client HTTP de l'API versionnée : l'interface ne connaît pas le modèle.

La configuration vient de .env ou de l'environnement : API_URL et API_KEY.
"""
import os
from collections import Counter
from dataclasses import dataclass, field
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

load_dotenv()

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
API_KEY = os.environ.get("API_KEY", "")
VERDICTS = {
    "POSITIVE": "Avis positif",
    "NEGATIVE": "Avis négatif",
    "INDETERMINE": "Je ne sais pas : à faire vérifier par un humain",
}
INJOIGNABLE = "API injoignable : lancez d'abord uvicorn api.main:app"
REFUS = "Texte refusé : vide, fait d'espaces, ou de plus de 2000 caractères."
SANS_MODELE = "Modèle non chargé : python src/train.py, puis relancer l'API."
CLE = "Clé d'API absente ou refusée : configurez API_KEY dans .env."
QUESTION_INVALIDE = "Saisis une question de 3 à 500 caractères."


@dataclass
class Reponse:
    """Ce que l'interface affiche : un verdict, ou un message d'erreur lisible."""

    ok: bool
    label: str | None = None
    score: float | None = None
    message: str = ""


@dataclass
class CitationRag:
    source: str
    section: str
    extrait: str


@dataclass
class ReponseRag:
    ok: bool
    message: str
    hors_corpus: bool = False
    citations: list[CitationRag] = field(default_factory=list)
    confiance: float | None = None
    sources: list[dict] = field(default_factory=list)
    llm_appele: bool = False
    citations_rejetees: int = 0
    latence_s: float | None = None


def creer_session() -> httpx.Client:
    """La connexion à l'API, avec la clé client chargée côté serveur Streamlit."""
    return httpx.Client(base_url=API_URL, timeout=10)


def _headers() -> dict[str, str]:
    return {"X-API-Key": API_KEY} if API_KEY else {}


def _code_erreur(reponse: httpx.Response) -> str:
    try:
        return str(reponse.json()["erreur"]["code"])
    except (ValueError, KeyError, TypeError):
        return ""


def sante(session: httpx.Client) -> Reponse:
    try:
        r = session.get("/v1/health", headers=_headers())
    except httpx.TransportError:
        return Reponse(False, message=INJOIGNABLE)
    if r.status_code == 200:
        return Reponse(True, message=r.json()["model"])
    code = _code_erreur(r)
    if code == "MODELE_INDISPONIBLE":
        return Reponse(False, message=SANS_MODELE)
    if code in {"NON_AUTHENTIFIE", "ACCES_REFUSE"}:
        return Reponse(False, message=CLE)
    return Reponse(False, message=f"Erreur de l'API ({r.status_code}).")


def predire(session: httpx.Client, texte: str) -> Reponse:
    try:
        r = session.post("/v1/predict", json={"text": texte}, headers=_headers())
    except httpx.TransportError:
        return Reponse(False, message=INJOIGNABLE)
    if r.status_code == 200:
        corps = r.json()
        return Reponse(True, label=corps["label"], score=corps["score"])
    code = _code_erreur(r)
    if code == "ENTREE_INVALIDE":
        return Reponse(False, message=REFUS)
    if code == "MODELE_INDISPONIBLE":
        return Reponse(False, message=SANS_MODELE)
    if code in {"NON_AUTHENTIFIE", "ACCES_REFUSE"}:
        return Reponse(False, message=CLE)
    return Reponse(False, message=f"Erreur interne de l'API ({r.status_code}).")


def predire_lot(session: httpx.Client, textes: list[str]) -> list[Reponse]:
    return [predire(session, texte) for texte in textes]


def interroger_cours(session: httpx.Client, question: str, k: int = 4, tp: str | None = None) -> ReponseRag:
    question = question.strip()
    if not 3 <= len(question) <= 500:
        return ReponseRag(False, QUESTION_INVALIDE)

    try:
        corps = {"question": question, "k": k}
        if tp:
            corps["tp"] = tp
        retour = session.post("/v1/rag/ask", json=corps, timeout=300)
    except httpx.TimeoutException:
        return ReponseRag(False, "Le RAG a mis trop de temps à répondre. Réessaie dans un instant.")
    except httpx.TransportError:
        return ReponseRag(False, INJOIGNABLE)

    if retour.status_code in (404, 503):
        return ReponseRag(False, "Le RAG est indisponible. Vérifie que l’API TP7 est démarrée.")
    if retour.status_code == 422:
        return ReponseRag(False, QUESTION_INVALIDE)
    if retour.status_code != 200:
        return ReponseRag(False, f"Erreur du RAG ({retour.status_code}).")

    try:
        detail = retour.json()
        reponse = detail["answer"]
        citations = [CitationRag(**citation) for citation in reponse["citations"]]
        return ReponseRag(
            True, reponse["reponse"], reponse["hors_corpus"], citations,
            reponse.get("confiance"), detail.get("sources", []),
            detail.get("llm_appele", False), detail.get("citations_rejetees", 0),
            detail.get("latence_s"),
        )
    except (ValueError, KeyError, TypeError):
        return ReponseRag(False, "L’API a renvoyé une réponse RAG illisible.")


def _rag_requete(session: httpx.Client, methode: str, chemin: str, *, cle_admin: str = "", corps: dict | None = None) -> tuple[bool, dict | str]:
    try:
        rep = session.request(
            methode, chemin, json=corps, headers={"X-API-Key": cle_admin} if cle_admin else {},
            timeout=300,
        )
    except httpx.TransportError:
        return False, INJOIGNABLE
    if rep.status_code == 200:
        return True, rep.json()
    try:
        detail = rep.json().get("detail") or rep.json().get("erreur", {}).get("message")
    except (ValueError, TypeError):
        detail = None
    return False, detail or f"Erreur de l'API ({rep.status_code})."


def stats_cours(session: httpx.Client) -> tuple[bool, dict | str]:
    return _rag_requete(session, "GET", "/v1/rag/stats")


def documents_cours(session: httpx.Client) -> tuple[bool, dict | str]:
    return _rag_requete(session, "GET", "/v1/rag/documents")


def evaluer_recherche_cours(session: httpx.Client, cle_admin: str) -> tuple[bool, dict | str]:
    return _rag_requete(session, "GET", "/v1/rag/eval/recherche", cle_admin=cle_admin)


def ajouter_document_cours(session: httpx.Client, cle_admin: str, fichier: str, contenu: str, remplacer: bool) -> tuple[bool, dict | str]:
    return _rag_requete(
        session, "POST", "/v1/rag/documents", cle_admin=cle_admin,
        corps={"fichier": fichier, "contenu": contenu, "remplacer": remplacer},
    )


def retirer_document_cours(session: httpx.Client, cle_admin: str, fichier: str) -> tuple[bool, dict | str]:
    return _rag_requete(
        session, "DELETE", f"/v1/rag/documents/{quote(fichier, safe='')}", cle_admin=cle_admin,
    )


def resumer(reponses: list[Reponse]) -> dict[str, int]:
    """Nombre d'avis par verdict ; les refus et les erreurs sont comptés à part."""
    compte = Counter(
        r.label if r.ok and r.label is not None else "REFUS OU ERREUR" for r in reponses
    )
    return dict(sorted(compte.items()))
