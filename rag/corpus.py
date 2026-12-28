"""Gestion des sources Markdown et synchronisation de leur index RAG."""
from __future__ import annotations

from pathlib import Path

from rag import ingest

MAX_DOCUMENT_BYTES = 1_000_000


def verifier_nom(nom: str) -> None:
    if (
        not nom
        or len(nom) > 120
        or not nom.lower().endswith(".md")
        or nom in {".", ".."}
        or "/" in nom
        or "\\" in nom
        or "\x00" in nom
        or Path(nom).name != nom
    ):
        raise ValueError("Nom de document invalide : utilisez un fichier .md sans chemin.")


def lister(dossier: Path | None = None) -> list[dict]:
    dossier = dossier or ingest.CORPUS_DIR
    return [
        {"fichier": f.name, "tp": ingest.tp_depuis_nom(f.name), "taille_octets": f.stat().st_size}
        for f in sorted(dossier.glob("*.md"))
        if f.is_file()
    ]


def synchroniser(rag, dossier: Path) -> dict:
    """Reconstruit l'index sur les fichiers actuels, y compris après un retrait."""
    col = rag.retriever.col
    ids = col.get()["ids"]
    if ids:
        col.delete(ids=ids)
    return ingest.ingerer(corpus_dir=dossier, col=col, emb=rag.retriever.emb)


def enregistrer(rag, nom: str, contenu: str, remplacer: bool = False, dossier: Path | None = None) -> dict:
    verifier_nom(nom)
    dossier = dossier or ingest.CORPUS_DIR
    donnees = contenu.encode("utf-8")
    if not contenu.strip() or len(donnees) > MAX_DOCUMENT_BYTES or "\x00" in contenu:
        raise ValueError("Document vide, illisible ou supérieur à 1 Mo.")
    cible = dossier / nom
    if cible.exists() and not remplacer:
        raise FileExistsError(nom)
    avant = cible.read_bytes() if cible.exists() else None
    temporaire = dossier / f".{nom}.tmp"
    temporaire.write_bytes(donnees)
    temporaire.replace(cible)
    try:
        bilan = synchroniser(rag, dossier)
    except Exception:
        if avant is None:
            cible.unlink(missing_ok=True)
        else:
            cible.write_bytes(avant)
        synchroniser(rag, dossier)
        raise
    return {"fichier": nom, "total": rag.retriever.col.count(), "bilan": bilan}


def retirer(rag, nom: str, dossier: Path | None = None) -> dict:
    verifier_nom(nom)
    dossier = dossier or ingest.CORPUS_DIR
    cible = dossier / nom
    if not cible.is_file():
        raise FileNotFoundError(nom)
    if len(lister(dossier)) == 1:
        raise ValueError("Conservez au moins un document dans le corpus.")
    avant = cible.read_bytes()
    cible.unlink()
    try:
        bilan = synchroniser(rag, dossier)
    except Exception:
        cible.write_bytes(avant)
        synchroniser(rag, dossier)
        raise
    return {"fichier": nom, "total": rag.retriever.col.count(), "bilan": bilan}
