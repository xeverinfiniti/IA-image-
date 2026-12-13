# 📓 Carnet de bord — Photo Detect IA

> Ce fichier est la **mémoire du projet** : état actuel, décisions prises, prochaines étapes.
> Un nouvel assistant (ou un collaborateur) peut tout comprendre en lisant ce fichier + le README.

**Dernière mise à jour :** session de l'entraînement général Kaggle (en cours).

---

## 🎯 Le projet en une phrase

IA d'analyse de photos qui détermine **où** et **quand** une photo a été prise,
avec un **score de crédibilité 0-100** — gratuite, éco-responsable, 100 % en français.

**Règle d'or :** l'IA ne regarde que les **pixels** (jamais de coordonnées en entrée ; le GPS sert uniquement d'étiquette d'entraînement, façon WorldGuesser/GeoGuessr).

**Stratégie :** 1 modèle **général** (monde entier, pays) + 1 modèle **spécialisé France** (villes). 🇫🇷

---

## ✅ Ce qui est fait (sur GitHub)

| Composant | Fichier | État |
|---|---|---|
| Lecture EXIF (date, GPS, HEIC, appareil) | `photo_detect/exif_reader.py` | testé |
| Géolocalisation IA (GeoCLIP + clustering) | `photo_detect/geolocator.py`, `refine.py` | testé (cohérence 90 %) |
| Crédibilité + bonus multi-photos | `photo_detect/credibility.py` | testé (98/100 avec GPS) |
| Mode éco (cache, int8, vignettes 512 px) | `result_cache.py`, `content_analyzer.py` | testé |
| Interface gradio multi-photos + carte Esri | `app.py` | fonctionnelle |
| Notebook Colab complet | `notebook/photo_detect_colab.ipynb` | à jour |
| Site vitrine | `site/index.html` (GitHub Pages) | en ligne |
| Notebook entraînement modèle général | `training/train_geoloc_kaggle.ipynb` | lancé sur Kaggle |
| Notebook entraînement France (villes) | `training/train_france_kaggle.ipynb` | prêt, pas lancé |
| Collecteur photos France (Wikimedia Commons) | `training/collect_france_commons.ipynb` | prêt, pas lancé |

---

## 🔄 En cours / en attente

1. **Entraînement général sur Kaggle** (GPU T4 x2) → produira `geoloc_head.pt` + `geoloc_labels.json`
   - ⚠️ **Télécharger ces 2 fichiers depuis le panneau Output AVANT de fermer la session !**
   - Une copie tournait aussi sur Colab (à distinguer : `geoloc_head_colab.pt`)
2. **Étape France** : à lancer quand le modèle général est validé
3. **Fusion Kaggle + Colab** : reportée (« plus tard »)

---

## 🗺️ Prochaines étapes (ordre prévu)

1. Analyser les résultats du modèle général (précision top-1/top-5 + km médian)
2. Lancer `training/train_france_kaggle.ipynb` (base OSV-5M filtrée France, étiquette = ville)
3. Lancer `training/collect_france_commons.ipynb` (photos variées + licences CC + `provenance.csv`)
4. Fusionner les datasets : OSV-5M (masse) + Commons (variété)
5. Combiner les 2 modèles dans l'interface : « pays = France ? → quelle ville ? »
6. Idées plus tard : OCR des panneaux (EasyOCR), rapport PDF, version anglaise du site

---

## 🎓 Plan d'apprentissage (accord pédagogique)

L'utilisateur apprend à coder : quand l'étape France démarre sérieusement,
il écrit lui-même des cellules (je donne les consignes, je relis, j'indique — pas les solutions) :

1. 🟢 Cellule de configuration (variables, commentaires)
2. 🟢 Filtre pandas « garder la France »
3. 🟡 Statistiques par ville + graphique
4. 🟡 Fonction `haversine` (distance entre 2 coordonnées) + test Paris→Lyon ≈ 400 km
5. 🔴 Liste `CLUES_FR` des indices visuels français (créativité de l'utilisateur)

---

## 📌 Décisions et règles importantes

- **Pas de photos des réseaux sociaux** pour l'entraînement (ToS, RGPD, étiquettes peu fiables)
  → **Wikimedia Commons** (licences CC0/CC BY/CC BY-SA uniquement, provenance enregistrée)
- **Éco-responsabilité** : vignettes 512 px, quantification int8, caches, lire les zips à distance (HTTP Range), supprimer les sessions GPU inutiles
- **Jamais de secret dans le chat ou le code** (clé API Kaggle déjà révélée une fois → révoquée)
- **Commits** : `git -c commit.gpgsign=false commit -m "..."` (signature GPG désactivée dans le sandbox)
- Dépôt : `xeverinfiniti/IA-image-` (ancien nom : nilshazouard-tech → les vieux liens Pages renvoient 410)
- Quota Kaggle : ~30 h GPU/semaine, reset **samedi 00 h 00 UTC**
- Un collaborateur travaillera sur l'interface (branche + PR, pas de push direct sur main)

---

## 🔗 Liens essentiels

- Dépôt : https://github.com/xeverinfiniti/IA-image-
- Site : https://xeverinfiniti.github.io/IA-image-/
- Dataset : https://huggingface.co/datasets/osv5m/osv5m (CC BY-SA 4.0)
- GeoCLIP : modèle `geoclip` (pip), CLIP : `openai/clip-vit-base-patch32`
