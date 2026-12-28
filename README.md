# Analyse de sentiment et questions sur un corpus de cours

Projet pédagogique personnalisé pour **Hiba Sabri** (GitHub : [sabrihiba](https://github.com/sabrihiba)). Il réunit un classifieur d'avis clients en français et un assistant de questions réponses fondé sur les documents du cours. Le problème traité est double : classer un avis avec un score et répondre à une question en citant des passages retrouvés, avec abstention lorsque les éléments sont insuffisants.

## Architecture et fonctionnalités

- `src/` : création du jeu de démonstration, entraînement, évaluation et paquet Python `sentiment_app` (TF-IDF et régression logistique, scikit-learn).
- `api/` : API FastAPI, routes historiques et `/v1`, validation Pydantic, clés client et administrateur. Le RAG est facultatif (`RAG_ACTIVE=1`).
- `rag/` et `llm/` : ingestion Markdown, index ChromaDB, embeddings Sentence Transformers, interrogation d'un serveur compatible OpenAI et vérification des citations.
- `ui/` : interface Streamlit ; `web/` : client web autonome avec tests JavaScript.
- `data/` : exemples, jeu d'or, corpus et questions d'évaluation. `models/` reçoit le modèle entraîné, exclu du dépôt.
- `tests/` : tests Python ; `scripts/` : vérifications et utilitaires ; `docs/` : fiches et comptes rendus ; `etapes/` : étapes Docker du cours.

Le modèle de démonstration et ses métriques proviennent d'un petit jeu synthétique. Ils ne prouvent pas une performance en production. `models/metrics.json` est un résultat fourni avec le projet ; il faut réentraîner pour le reproduire dans son environnement.

## Installation locale

Utiliser Python 3.11 ou 3.12. Depuis ce dossier :

```bash
python -m venv .venv
# Linux/macOS : source .venv/bin/activate
# PowerShell : .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/make_demo.py
python src/train.py
```

Pour l'API et l'interface seules, `requirements-api.txt` et `requirements-ui.txt` contiennent les dépendances correspondantes. Le RAG nécessite aussi `requirements-rag.txt`, PyTorch et un modèle d'embeddings téléchargé à l'avance ; voir `data/corpus/TP7_prerequis.md`. La première installation peut être longue.

Copier `.env.example` vers `.env`, générer deux clés aléatoires d'au moins 16 caractères, puis renseigner `API_KEYS` et `API_KEY`. Ne jamais versionner `.env`. Les valeurs `REMPLACER_...` sont des exemples et doivent être changées. Pour le RAG, ajouter les paramètres de `.env.rag.example` et démarrer Ollama avec le modèle choisi.

## Exécution

```bash
python -m uvicorn api.main:app --reload
python -m streamlit run ui/app.py
```

API : <http://127.0.0.1:8000/docs>. L'interface utilise `API_URL` et `API_KEY`. La route `/v1/predict` exige une clé client ou administrateur ; les modifications du corpus et sa réingestion exigent une clé administrateur. Le modèle `models/sentiment.joblib` doit exister avant de lancer l'API. Pour activer le RAG local :

```bash
python -m rag.ingest --vider
# Définir RAG_ACTIVE=1 dans .env, puis relancer l'API.
```

Docker Compose utilise également un modèle déjà entraîné dans `models/` et un fichier `.env`. `docker compose up -d --build --wait` lance Ollama, l'indexation, l'API et l'interface. Pour un Ollama installé sur l'hôte, utiliser aussi `-f docker-compose.ollama-hote.yml`. Les ports par défaut sont 8000 pour l'API et 8501 pour l'interface ; ils sont configurables par `API_PORT` et `UI_PORT`.

## Vérification

```bash
python scripts/check_setup.py
python -m pytest -q
node --test web/client.test.mjs
```

La CI installe les dépendances, entraîne le modèle de démonstration, lance Ruff, Mypy, les tests Python et JavaScript, puis construit le paquet. Voir `TESTS.md` pour les contrôles détaillés. Les tests RAG nécessitent le modèle d'embeddings et les dépendances RAG ; les appels à Ollama sont simulés dans les tests unitaires.

Les énoncés et supports du cours conservent leur attribution d'origine. Cette personnalisation ne modifie ni leur contenu pédagogique ni les auteurs tiers.
