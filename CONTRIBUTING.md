# Contribuer

## Mise en route

```bash
git clone <url> BatiChif && cd BatiChif
python3 -m pytest tests -q          # 24 tests, aucune dépendance
python3 build.py --check            # assemble dist/BatiChif.html
```

## Règles du dépôt

1. **Une seule source de vérité.** Une compétence se modifie dans
   `src/data/competences/*.json`, jamais dans `skills/` (généré) ni dans
   `dist/` (assemblé). Après modification :

   ```bash
   python3 build.py && python3 scripts/generer_skills.py
   python3 scripts/validate_skills.py && python3 -m pytest tests -q
   ```

2. **Le fichier `dist/BatiChif.html` est versionné.** Il doit toujours
   correspondre aux sources : un commit qui touche `src/` touche `dist/`.

3. **Les formules vont dans le moteur.** Si une formule doit être exacte, elle
   vit dans `scripts/moteur/` avec un test — pas seulement dans une phrase de
   documentation.

4. **Les prix restent indicatifs.** Aucun prix « officiel » n'est accepté sans
   source datée et citable.

## Ajouter une compétence

Voir `docs/ARCHITECTURE.md` § « Ajouter une compétence ». En résumé : id en
minuscules avec tirets, famille existante ou nouvelle, lots 00 à 10, au moins
trois points de contrôle dont les références normatives sont citées précisément.

## Style

- Code JavaScript en modules IIFE, `'use strict'`, aucune dépendance externe.
- Python : type hints, `from __future__ import annotations`, aucune dépendance.
- Commentaires et libellés en **français** ; identifiants techniques en anglais
  ou en français selon le module, sans mélange à l'intérieur d'un même fichier.
- Messages d'erreur explicites : dire ce qui manque et quoi faire.

## Signaler un problème

Décrire : le projet (surface, lots), l'onglet, ce qui était attendu, ce qui
s'est produit. Pour un problème de chiffrage, joindre le JSON exporté
(`💾 Projet`) — il contient tout le dossier.
