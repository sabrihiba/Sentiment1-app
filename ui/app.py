"""Interface Streamlit pour analyser les avis et interroger le cours.

Lancer, API déjà démarrée dans un autre terminal : streamlit run ui/app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # pour importer ui.client

import pandas as pd
import streamlit as st

from ui import client
from ui.analytics import distribution_confiance

st.set_page_config(page_title="Analyse de sentiment", layout="wide")
st.title("Analyse de sentiment des avis")

session = client.creer_session()
etat = client.sante(session)
if etat.ok:
    st.caption(f"API prête : {etat.message}")
else:
    st.error(etat.message)

onglet_avis, onglet_lot, onglet_cours, onglet_corpus = st.tabs(
    ["Un avis", "Un fichier d'avis", "Questions sur le cours", "Corpus du cours"]
)

with onglet_avis:
    texte = st.text_area("Avis client")
    if st.button("Analyser"):
        reponse = client.predire(session, texte)
        if reponse.ok and reponse.label is not None and reponse.score is not None:
            st.metric(client.VERDICTS[reponse.label], f"{reponse.score:.0%}")
            if reponse.label == "INDETERMINE":
                st.info("La confiance est sous le seuil d'abstention : un humain doit trancher.")
        elif reponse.message == client.REFUS:
            st.warning(reponse.message)
        else:
            st.error(reponse.message)

with onglet_lot:
    fichier = st.file_uploader("Fichier CSV avec une colonne text", type="csv")
    if fichier is not None:
        try:
            avis = pd.read_csv(fichier)
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
            st.error(f"Fichier CSV illisible : {exc}")
        else:
            if "text" not in avis.columns:
                st.error("Colonne text absente du fichier.")
            elif avis.empty:
                st.error("Le fichier CSV ne contient aucun avis.")
            else:
                reponses = client.predire_lot(session, avis["text"].fillna("").astype(str).tolist())
                avis["verdict"] = [
                    client.VERDICTS[r.label] if r.ok and r.label else r.message for r in reponses
                ]
                avis["confiance"] = [r.score for r in reponses]
                st.dataframe(avis, use_container_width=True)
                st.write(client.resumer(reponses))

                st.subheader("Répartition des verdicts")
                st.bar_chart(avis["verdict"].value_counts())

                st.subheader("Distribution de la confiance")
                st.bar_chart(distribution_confiance(avis["confiance"]))
                st.caption("Les avis dont le verdict est indéterminé (score strictement sous 0,60) sont à vérifier par un humain.")

                st.download_button(
                    "Télécharger les résultats", avis.to_csv(index=False),
                    file_name="resultats.csv", mime="text/csv"
                )


def afficher_reponse_cours(question, resultat):
    st.markdown(f"**Question :** {question}")
    if resultat.hors_corpus:
        st.warning(resultat.message)
    else:
        st.success(resultat.message)

    colonnes = st.columns(4)
    colonnes[0].metric("Abstention", "oui" if resultat.hors_corpus else "non")
    colonnes[1].metric("Modèle appelé", "oui" if resultat.llm_appele else "non")
    colonnes[2].metric("Citations rejetées", resultat.citations_rejetees)
    colonnes[3].metric(
        "Latence", f"{resultat.latence_s:.1f} s" if resultat.latence_s is not None else "n.d."
    )
    if resultat.confiance is not None:
        st.caption(f"Confiance déclarée par le modèle : {resultat.confiance:.0%} (estimation du modèle)")

    st.subheader(f"Citations vérifiées ({len(resultat.citations)})")
    for citation in resultat.citations:
        st.markdown(f"**{citation.source}**, section « {citation.section} »")
        st.code(citation.extrait, language=None)
    if not resultat.citations:
        st.write("Aucune citation.")

    st.subheader(f"Passages retrouvés ({len(resultat.sources)})")
    if resultat.sources:
        st.dataframe(resultat.sources, hide_index=True, use_container_width=True)


with onglet_cours:
    stats_ok, stats = client.stats_cours(session)
    if stats_ok:
        st.caption(f"Index du cours : {stats['chunks']} passages · modèle {stats['modele_llm']}")
    else:
        st.error(str(stats))

    tp = st.selectbox("Limiter à un TP", ["Tous", *[f"TP{i}" for i in range(1, 8)]])
    k = st.slider("Nombre de passages (k)", min_value=1, max_value=8, value=4)
    with st.form("questions_cours"):
        question = st.text_area(
            "Ta question sur le cours",
            placeholder="Quelle est la taille maximale d'un chunk dans le cours ?",
            max_chars=500,
        )
        question_posee = st.form_submit_button("Poser la question")

    if question_posee:
        with st.spinner("Recherche dans le cours…"):
            resultat = client.interroger_cours(session, question, k=k, tp=None if tp == "Tous" else tp)
        if not resultat.ok:
            st.error(resultat.message)
        else:
            historique = st.session_state.setdefault("historique_cours", [])
            historique.insert(0, (question.strip(), resultat))
            del historique[5:]

    historique = st.session_state.get("historique_cours", [])
    if historique:
        afficher_reponse_cours(*historique[0])
        if len(historique) > 1:
            st.subheader("Questions précédentes")
            for ancienne_question, ancienne_reponse in historique[1:]:
                with st.expander(ancienne_question):
                    afficher_reponse_cours(ancienne_question, ancienne_reponse)
        if st.button("Effacer l'historique"):
            st.session_state["historique_cours"] = []
            st.rerun()


with onglet_corpus:
    st.caption("Documents Markdown utilisés pour répondre aux questions du cours.")
    resultat_precedent = st.session_state.pop("corpus_resultat", None)
    if resultat_precedent:
        st.success(resultat_precedent)

    documents_ok, documents_rep = client.documents_cours(session)
    documents = documents_rep["documents"] if documents_ok else []
    if documents_ok:
        st.subheader(f"Documents du corpus ({len(documents)})")
        st.dataframe(documents, hide_index=True, use_container_width=True)
    else:
        st.error(str(documents_rep))

    cle_admin = st.text_input("Clé administrateur", type="password", help="Clé avec le rôle admin dans API_KEYS du fichier .env")

    st.subheader("Ajouter ou remplacer un document")
    st.caption("Utilisez un fichier .md en UTF-8. Son contenu sera utilisé par le RAG.")
    document = st.file_uploader("Document Markdown (.md)", type="md")
    remplacer = st.checkbox("Remplacer le document s'il existe déjà")
    if st.button("Ajouter et réindexer"):
        if not cle_admin:
            st.error("Saisissez la clé administrateur.")
        elif document is None:
            st.error("Choisissez un fichier .md.")
        else:
            try:
                contenu = document.getvalue().decode("utf-8-sig")
            except UnicodeDecodeError:
                st.error("Le document doit être encodé en UTF-8.")
            else:
                with st.spinner("Réindexation du corpus…"):
                    ok, reponse = client.ajouter_document_cours(
                        session, cle_admin, document.name, contenu, remplacer
                    )
                if ok:
                    st.session_state["corpus_resultat"] = f"{document.name} ajouté ; index à jour ({reponse['total']} passages)."
                    st.rerun()
                else:
                    st.error(str(reponse))

    st.subheader("Retirer un document")
    if documents:
        a_retirer = st.selectbox("Document à retirer", [d["fichier"] for d in documents])
        confirmer = st.checkbox(f"Confirmer le retrait de {a_retirer}")
        if st.button("Retirer et réindexer", disabled=not confirmer):
            if not cle_admin:
                st.error("Saisissez la clé administrateur.")
            else:
                with st.spinner("Réindexation du corpus…"):
                    ok, reponse = client.retirer_document_cours(session, cle_admin, a_retirer)
                if ok:
                    st.session_state["corpus_resultat"] = f"{a_retirer} retiré ; index à jour ({reponse['total']} passages)."
                    st.rerun()
                else:
                    st.error(str(reponse))

    st.subheader("Vérifier le seuil RAG")
    if st.button("Revérifier le seuil"):
        if not cle_admin:
            st.error("Saisissez la clé administrateur.")
        else:
            with st.spinner("Évaluation de la recherche…"):
                ok, mesure = client.evaluer_recherche_cours(session, cle_admin)
            if ok:
                st.write({cle: mesure[cle] for cle in ("rappel@k", "score_top_min_in", "score_top_max_out", "seuil")})
                if mesure["seuil"] < mesure["score_top_min_in"]:
                    st.success("Le seuil est sous le score minimal des questions du cours.")
                else:
                    st.warning("Le seuil peut refuser des questions du cours. Ajustez RAG_SEUIL dans .env puis redémarrez l'API.")
            else:
                st.error(str(mesure))
