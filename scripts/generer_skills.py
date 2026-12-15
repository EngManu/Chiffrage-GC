#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génère les Skills au format ouvert « Agent Skills » depuis la source unique
`src/data/competences/*.json`.

    python3 scripts/generer_skills.py            # écrit skills/<id>/SKILL.md
    python3 scripts/generer_skills.py --verifier # échoue si un fichier diverge

Le format est celui décrit sur https://agentskills.io :
un dossier par compétence, contenant SKILL.md avec un frontmatter YAML
(name identique au dossier, description ≤ 1024 caractères) et un corps
Markdown de préférence < 500 lignes. Les références longues vont dans
references/ du dossier.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DATA = RACINE / "src" / "data" / "competences"
SORTIE = RACINE / "skills"

LICENCE = "MIT"


def charger() -> list:
    fiches = []
    for f in sorted(DATA.glob("*.json")):
        fiches.extend(json.loads(f.read_text(encoding="utf-8")))
    return fiches


def description(c: dict) -> str:
    """La description décide du déclenchement du skill : elle dit quoi et quand."""
    lots = ", ".join(c.get("lots") or [])
    quand = "; ".join(q.rstrip(".") for q in (c.get("quand") or []))
    d = (f"{c['resume'].rstrip('.')}. "
         f"À utiliser sur les lots {lots} : {quand}. "
         f"Fournit la méthode, les formules de métré, les points de contrôle et les ratios de {c['nom'].lower()}.")
    d = " ".join(d.split())
    if len(d) > 1024:
        d = d[:1020].rsplit(" ", 1)[0] + " …"
    return d


def frontmatter(c: dict) -> str:
    desc = description(c).replace('"', "'")
    return "\n".join([
        "---",
        f"name: {c['id']}",
        f'description: "{desc}"',
        f"license: {LICENCE}",
        "compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills",
        "metadata:",
        f"  famille: {c['famille']}",
        f"  lots: {', '.join(c.get('lots') or [])}",
        f"  source: src/data/competences (généré — ne pas éditer à la main)",
        "---",
        "",
        "",
    ])


def corps(c: dict) -> str:
    L = [f"# {c['nom']}", ""]
    L += [f"**Famille** : {c['famille']} · **Lots** : {', '.join(c.get('lots') or [])}", ""]
    L += [c["resume"], ""]

    L += ["## Quand l'utiliser", ""]
    L += [f"- {q}" for q in c.get("quand") or []]
    L += ["", "## Quand ne pas l'utiliser", "",
          "- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.",
          "- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.",
          ""]

    L += ["## Entrées nécessaires", ""]
    L += ["- Plans ou métré existant, avec indice de révision",
          "- Descriptif / CCTP et niveau de finition attendu",
          "- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)",
          ""]

    L += ["## Méthode", ""]
    for i, m in enumerate(c.get("methode") or [], 1):
        L.append(f"{i}. {m}")

    if c.get("formules"):
        L += ["", "## Formules", "", "| Grandeur | Formule | Remarque |", "| --- | --- | --- |"]
        for f in c["formules"]:
            L.append(f"| {f['nom']} | `{f['expression']}` | {f.get('note', '')} |")

    if c.get("controles"):
        L += ["", "## Points de contrôle", "",
              "Chaque point a une gravité : **bloquant** (le dossier ne sort pas), "
              "**majeur** (à traiter avant envoi), **mineur** (à signaler).", "",
              "| Gravité | Point | Référence |", "| --- | --- | --- |"]
        for k in c["controles"]:
            L.append(f"| {k['gravite']} | {k['point']} | {k.get('ref', '')} |")

    if c.get("ratios"):
        L += ["", "## Ratios de contrôle", "",
              "| Poste | Valeur | Unité |", "| --- | --- | --- |"]
        for r in c["ratios"]:
            L.append(f"| {r['poste']} | {r['valeur']} | {r.get('unite', '')} |")
        L += ["", "*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*"]

    if c.get("erreurs"):
        L += ["", "## Erreurs fréquentes", ""]
        L += [f"- {e}" for e in c["erreurs"]]

    if c.get("questions"):
        L += ["", "## Questions à poser avant de chiffrer", ""]
        L += [f"- {q}" for q in c["questions"]]

    if c.get("livrables"):
        L += ["", "## Livrables attendus", ""]
        L += [f"- {l}" for l in c["livrables"]]

    L += ["", "## Ce que ce skill ne fait pas", "",
          "- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.",
          "- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.",
          "- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.",
          "", "## Utilisation dans BatiChif", "",
          "La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,",
          "ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.",
          ""]
    return "\n".join(L)


def contenu(c: dict) -> str:
    return frontmatter(c) + corps(c)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verifier", action="store_true",
                    help="ne rien écrire, échouer si un SKILL.md diverge")
    args = ap.parse_args()

    fiches = charger()
    ecrits, divergents = 0, []
    for c in fiches:
        dossier = SORTIE / c["id"]
        texte = contenu(c)
        if args.verifier:
            cible = dossier / "SKILL.md"
            if not cible.exists() or cible.read_text(encoding="utf-8") != texte:
                divergents.append(c["id"])
            continue
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "SKILL.md").write_text(texte, encoding="utf-8")
        ecrits += 1

    if args.verifier:
        if divergents:
            print("SKILL.md divergents (relancer generer_skills.py) :", ", ".join(divergents))
            raise SystemExit(1)
        print(f"  ✓ {len(fiches)} skills à jour")
        return

    # catalogue
    par_famille = {}
    for c in fiches:
        par_famille.setdefault(c["famille"], []).append(c)
    L = ["# Catalogue des compétences", "",
         f"{len(fiches)} compétences, au format ouvert Agent Skills.", ""]
    for fam, items in par_famille.items():
        L += [f"## {fam}", "", "| Skill | Lots | Ce qu'il apporte |", "| --- | --- | --- |"]
        for c in items:
            L.append(f"| [`{c['id']}`]({c['id']}/SKILL.md) | {', '.join(c.get('lots') or [])} | {c['resume']} |")
        L.append("")
    (SORTIE / "README.md").write_text("\n".join(L), encoding="utf-8")
    print(f"  ✓ {ecrits} skills écrits dans {SORTIE.relative_to(RACINE)}/")


if __name__ == "__main__":
    main()
