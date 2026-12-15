#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vérifie que les Skills respectent le format ouvert Agent Skills.

Contrôles :
  • un dossier par skill, avec un SKILL.md ;
  • frontmatter YAML présent, champs `name` et `description` obligatoires ;
  • `name` identique au nom du dossier, en minuscules / chiffres / tirets ;
  • description ≤ 1024 caractères ;
  • corps ≤ 500 lignes (recommandation de la spécification) ;
  • fichiers référencés par un chemin relatif existants.

    python3 scripts/validate_skills.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SKILLS = RACINE / "skills"

NOM_VALIDE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LIEN_RELATIF = re.compile(r"\]\(([^)\s]+)\)")


def lire_frontmatter(texte: str):
    if not texte.startswith("---"):
        return None, texte
    fin = texte.find("\n---", 3)
    if fin < 0:
        return None, texte
    bloc = texte[3:fin].strip("\n")
    corps = texte[fin + 4:]
    champs = {}
    for ligne in bloc.splitlines():
        if not ligne.strip() or ligne.startswith(" ") or ":" not in ligne:
            continue
        cle, val = ligne.split(":", 1)
        champs[cle.strip()] = val.strip().strip('"').strip("'")
    return champs, corps


def main() -> int:
    if not SKILLS.exists():
        print("dossier skills/ introuvable")
        return 1
    erreurs, n = [], 0
    for dossier in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
        n += 1
        fiche = dossier / "SKILL.md"
        if not fiche.exists():
            erreurs.append(f"{dossier.name} : SKILL.md absent")
            continue
        texte = fiche.read_text(encoding="utf-8")
        champs, corps = lire_frontmatter(texte)
        if champs is None:
            erreurs.append(f"{dossier.name} : frontmatter YAML absent")
            continue
        nom = champs.get("name", "")
        desc = champs.get("description", "")
        if not nom:
            erreurs.append(f"{dossier.name} : champ name manquant")
        elif nom != dossier.name:
            erreurs.append(f"{dossier.name} : name « {nom} » différent du dossier")
        if not NOM_VALIDE.match(nom or ""):
            erreurs.append(f"{dossier.name} : name non conforme (minuscules, chiffres, tirets)")
        if not desc:
            erreurs.append(f"{dossier.name} : champ description manquant")
        elif len(desc) > 1024:
            erreurs.append(f"{dossier.name} : description de {len(desc)} caractères (> 1024)")
        lignes = corps.count("\n") + 1
        if lignes > 500:
            erreurs.append(f"{dossier.name} : corps de {lignes} lignes (> 500)")
        for lien in LIEN_RELATIF.findall(corps):
            if lien.startswith(("http", "#")):
                continue
            if not (dossier / lien).exists():
                erreurs.append(f"{dossier.name} : lien relatif cassé → {lien}")

    if erreurs:
        print(f"{len(erreurs)} problème(s) sur {n} skills :")
        for e in erreurs:
            print("  ✗", e)
        return 1
    print(f"  ✓ {n} skills conformes au format Agent Skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
