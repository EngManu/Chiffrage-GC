# Journal des modifications

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) ;
le projet suit une version simple MAJEUR.MINEUR.CORRECTIF.

## [1.1.0] — 2026-12-14

### Ajouté
- **27 compétences métier** au format ouvert Agent Skills
  (`skills/<id>/SKILL.md`) : métré, gros œuvre, enveloppe, second œuvre,
  lots techniques, réglementaire, exécution. Méthode, formules, points de
  contrôle gradués, ratios, erreurs fréquentes, questions à poser.
- **Source unique** `src/data/competences/*.json` : `build.py` l'injecte dans
  la plateforme, `scripts/generer_skills.py` en génère les `SKILL.md`.
- Onglet **Compétences** : application des fiches au projet, suggestions
  automatiques, checklists cochables, exports Markdown par fiche.
- Onglet **Audit** : score de préparation, mention A/B/C/D, constats gradués
  avec action et référence (complétude, prix, arithmétique, marge, ratios,
  doublons, mentions du devis, planning, points de contrôle métier),
  rapports Markdown et CSV.
- **Moteur Python** sans dépendance : `quantites.py`, `prix.py`, `planning.py`
  (chemin critique, jours fériés français), `audit.py`.
- CLI `scripts/batchif.py` : `audit`, `dqe`, `prix`, `metre`, `planning`, `skills`.
- 24 tests (`tests/test_moteur.py`), validation du format Agent Skills
  (`scripts/validate_skills.py`), CI GitHub Actions.
- Documentation : architecture, guide utilisateur, sources et limites,
  publication sur GitHub.

### Modifié
- Le dépôt passe d'un fichier HTML unique à un projet source assemblé :
  `src/` → `dist/BatiChif.html` via `build.py`.
- `src/js/stockage.js` : si `localStorage` est indisponible (aperçu en iframe
  sandboxée, navigation privée stricte), la plateforme bascule sur un stockage
  en mémoire au lieu de lever une `SecurityError`.
- Les onglets additionnels sont gérés par `src/js/onglets.js`, sans toucher au
  cœur de l'interface.

### Notes
- Le projet JSON embarque désormais `skills: { appliquees, coches }` ; les
  dossiers exportés avant cette version restent lisibles (champ optionnel).

## [1.0.0] — version d'origine

- Plateforme BatiChif v6 : dépôt de plan, métré, chiffrage, arbitrage,
  planning, documents, équipe, profil, base de prix, historique et portefeuille.
