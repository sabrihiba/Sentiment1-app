# Rapport d'audit du projet

**Personnalisation :** Hiba Sabri — [sabrihiba](https://github.com/sabrihiba)  
**Date de vérification :** 28 décembre 2026

## Périmètre et architecture

L'inventaire récursif initial compte 136 fichiers et 23 sous-dossiers. Il comprend les fichiers cachés de configuration, les sources Python, l'interface Streamlit et le client web, les tests, le notebook, les jeux de données, le corpus RAG, les documents pédagogiques, les configurations Docker et CI. Aucun PDF, document Office ou présentation n'est présent. Le dossier fourni ne contient pas de répertoire `.git` : son historique et ses métadonnées de commit ne sont donc pas vérifiables.

Le classifieur est entraîné par `src/train.py`, sauvegardé dans `models/sentiment.joblib`, puis chargé par `sentiment_app` et l'API FastAPI. Le RAG indexe `data/corpus/` dans ChromaDB et utilise un serveur LLM compatible OpenAI. L'interface Streamlit consomme l'API. Les fichiers `etapes/` et les énoncés TP sont des supports pédagogiques, conservés.

## Problèmes constatés et corrections

| Constat | Correction | Fichiers |
| --- | --- | --- |
| README limité à l'étape initiale ; chemins et prérequis incomplets. | Documentation de l'architecture actuelle, de l'entraînement, de la configuration, de Docker et des tests. | `README.md` |
| Aucun modèle entraîné dans l'archive, ce qui empêche le démarrage de l'API. | Génération du jeu de démonstration et entraînement local. Le modèle reste exclu de Git par la configuration existante. | `data/demo_reviews.csv`, `models/sentiment.joblib`, `models/metrics.json` |
| Import direct de `sentiment_app` impossible sans installation préalable du paquet. | Version de repli lors de l'exécution depuis les sources. | `src/sentiment_app/__init__.py` |
| Réingestion RAG accessible sans authentification, alors qu'elle modifie l'index. | Autorisation administrateur requise ; clés chargées aussi par l'application RAG autonome ; test adapté. | `api/rag_router.py`, `api/rag_main.py`, `tests/test_rag.py` |
| Ligne de commande répétée dans l'étape finale de la CI. | Suppression de la répétition. | `.github/workflows/ci.yml` |
| Tableau d'identité du README laissé avec des espaces réservés. | Présentation de Hiba Sabri et de son profil GitHub, sans revendiquer la rédaction des supports tiers. | `README.md` |

Aucun fichier nécessaire n'a été supprimé. Les supports de cours portant le crédit de **A. Larhlimi** sont conservés : il s'agit d'un autre auteur et non de l'identité recherchée. Les modèles, chiffres et comptes rendus existants ne sont pas présentés comme des expériences personnelles de Hiba Sabri.

## Vérifications exécutées

| Vérification | Résultat observé |
| --- | --- |
| Inventaire récursif et recherche texte insensible à la casse (`rg`) | 136 fichiers initiaux ; aucune occurrence de l'ancienne identité dans les fichiers du projet. |
| `python -m compileall -q api llm rag scripts src tests ui` | Succès. |
| Analyse syntaxique finale avec `ast` et décodage `utf-8-sig` | 63 fichiers Python analysés sans erreur. Un script contient un BOM UTF-8, accepté par Python. |
| `python src/make_demo.py` | 290 avis générés, 145 positifs et 145 négatifs. |
| `python src/train.py` | Modèle créé ; F1 macro affiché : 0,879 sur 58 avis de test. Il s'agit du jeu synthétique, non d'une évaluation externe. |
| Prédiction directe avec `PYTHONPATH=src` | `positive`, score 0,669 pour une phrase d'essai. |
| `python scripts/check_setup.py` | 3 erreurs liées à l'environnement : pas de venv actif, `pytest` absent, pas de dépôt `.git` ; 1 avertissement pour Python 3.13. |
| `python -m pytest -q` | Non exécuté : module `pytest` absent. |
| Installation de `pytest` par pip | Échec : accès réseau bloqué (`WinError 10013`). |
| Import de l'application RAG | Non abouti : `chromadb` absent de cet environnement. |
| `python -m pip check` | Aucune dépendance installée déclarée comme cassée ; ce contrôle ne prouve pas que toutes les dépendances du projet sont installées. |

Le test modifié pour l'autorisation RAG a été mis à jour, mais son exécution reste à confirmer dans un environnement disposant des dépendances. Docker, Ollama, Node et le modèle d'embeddings n'ont pas pu être validés ici. La CI constitue le contrôle prévu sur un environnement complet.

## Identité et provenance

La recherche initiale n'a trouvé aucune mention personnelle de l'ancienne identité dans les contenus, commentaires ou métadonnées textuelles présents. Le nom apparaissait dans le nom du dossier fourni. Aucun auteur tiers n'a été remplacé. La sauvegarde de l'état initial est conservée hors du dossier livrable, dans le répertoire temporaire du poste.

Le dossier livrable a été renommé `APP_SENTIMENT_HIBA_SABRI`. La recherche finale insensible à la casse dans tous ses fichiers, y compris cachés, et dans leurs noms, n'a trouvé **aucune occurrence de l'ancienne identité**. Le nom du dossier parent fourni par l'environnement n'est pas modifiable dans cet espace de travail ; il ne fait pas partie du dossier livrable.

Les fichiers `models/sentiment.joblib` et `data/demo_reviews.csv` sont générés localement et ignorés par `.gitignore`. Pour un clone propre, exécuter `python src/make_demo.py` puis `python src/train.py` avant de démarrer l'API ou Docker.
