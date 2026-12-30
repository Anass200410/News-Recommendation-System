# LeBrief — prototype local

Une petite application d’actualités personnalisées avec React, Tailwind CSS, FastAPI et l’adaptateur d’inférence NRCLS.

## Démarrer l’API

Depuis la racine du projet :

```bash
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

L’API lit par défaut les articles de `data/test/news.tsv` et les comportements de `data/train/behaviors.tsv`. Les comptes, lectures et articles enregistrés sont conservés dans `lebrief_local.sqlite3`.

## Démarrer l’interface

Dans un autre terminal :

```bash
cd frontend
npm install
npm run dev
```

Ouvre ensuite `http://localhost:5173`.

## Images des rubriques

Les couvertures photo locales sont rangées dans `Category Images/`. Le mapping des catégories et sous-catégories est dans `frontend/src/services/categoryImages.js` ; Fitness et Weight Loss ont leurs propres visuels, et les autres sous-catégories utilisent l’image de leur catégorie. Les photos viennent d’Unsplash et leurs crédits sont dans `Category Images/README.md`. Aucun appel de génération d’image n’est fait au chargement de la page.

Les comptes sont créés depuis la page d’inscription. Il n’y a pas de compte de démonstration prérempli : un nouveau compte arrive sur un fil sans historique et peut choisir quelques thèmes pour guider les premières recommandations.

## Activer le modèle entraîné

À la fin de `system01.ipynb`, le notebook exporte trois fichiers dans `/kaggle/working/nrcls_v3/`. Copie-les dans `Output/` à la racine, comme dans l’arborescence du projet :

- `nrcls.pt`
- `news_vectors.npy`
- `bundle.joblib`

Redémarre ensuite l’API. Elle détecte `Output/` (ou `OUTPUT/`), `nrcls_v3/` ou les fichiers à la racine, charge NRCLS et classe les articles à partir de l’historique. Sans les artefacts, le fil de démarrage s’appuie sur les préférences et la popularité MIND.

Le répertoire d’artefacts peut être changé avec `NRCLS_ARTIFACT_DIR`. Les chemins de données peuvent être remplacés avec `NEWS_PATH` et `BEHAVIORS_PATH`.

## Écrans

- Connexion et inscription
- Fil « Aujourd’hui », lecture d’article et enregistrement
- Exploration par catégorie et sous-catégorie
- Historique, liste « À lire » et préférences
