# Couvertures photo des rubriques

Les images sont stockées localement en JPG, cadrées en paysage pour les cartes du fil. Elles proviennent d’Unsplash et sont utilisées selon la [licence Unsplash](https://unsplash.com/license). L’attribution n’est pas requise par cette licence, mais les photographes et pages source sont crédités dans [`SOURCES.md`](SOURCES.md).

Le mapping des rubriques est dans `frontend/src/services/categoryImages.js`. Les couvertures Fitness et Weight Loss se trouvent dans `health/` ; les sous-catégories sans image dédiée reprennent la couverture de leur catégorie parente. Les fichiers sont revalidés par le navigateur afin que le remplacement d’une photo locale soit visible après actualisation.
