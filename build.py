#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BatiChif — assembleur du fichier autonome.

Assemble les sources de src/ en un unique fichier HTML ouvrable hors ligne
(aucune dépendance réseau, aucun serveur) : dist/BatiChif.html

Ordre d'assemblage = ordre de dépendance des modules.

    python3 build.py            # construit dist/BatiChif.html
    python3 build.py --check    # construit puis vérifie la taille et les balises
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
SRC = RACINE / "src"
DIST = RACINE / "dist"

# (chemin, description) — l'ordre compte
MODULES = [
    ("js/stockage.js", "stockage de secours (localStorage indisponible)"),
    ("js/data.js", "données métier : lots, grandeurs, prix, cadences"),
    ("js/core.js", "cœur : projet, pièces, ouvrages, métré, chiffrage"),
    ("js/vendor/pdf.min.js", "pdf.js (lecture des plans PDF)"),
    ("js/plan.js", "lecture du plan, détection murs/ouvertures/pièces"),
    ("js/plan-metre.js", "plan & métré : étages, locaux, quantités, P.U validés"),
    ("js/agents.js", "agents métier par lot"),
    ("js/profil.js", "profil entreprise : marge, TVA, mentions"),
    ("js/pipeline.js", "orchestration du chiffrage complet"),
    ("js/planning.js", "planning / Gantt"),
    ("js/docs.js", "documents PDF (DQE, DPGF, devis, CCTP)"),
    ("js/excel.js", "classeurs Excel"),
    ("js/equipe.js", "équipe d'échelons (revue de projet)"),
    ("js/base.js", "base de prix et gabarits d'ouvrages"),
    ("js/historique.js", "historique et portefeuille"),
    ("js/skills.js", "registre des compétences métier (Agent Skills)"),
    ("js/audit.js", "contrôle qualité du chiffrage"),
    ("js/ui.js", "interface : onglets et rendus"),
    ("js/main.js", "démarrage"),
    ("js/liaison.js", "liaison des onglets : plan actif, chiffrage par défaut, bandeau"),
    ("js/plan-metre-ui.js", "plan & métré : dessin sur plan, paramètres DCE, tableaux"),
    ("js/onglets.js", "onglets additionnels — chargé après main.js (Plan & métré, Compétences, Audit)"),
    ("js/vendor/pdf.worker.b64.js", "worker pdf.js embarqué (base64)"),
]


def competences() -> list:
    """Charge et valide les fiches de src/data/competences/*.json (source unique)."""
    dossier = SRC / "data" / "competences"
    if not dossier.exists():
        raise SystemExit(f"dossier manquant : {dossier}")
    fiches, ids, problemes = [], set(), []
    for f in sorted(dossier.glob("*.json")):
        try:
            lot = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise SystemExit(f"JSON invalide dans {f.name} : {e}")
        if not isinstance(lot, list):
            raise SystemExit(f"{f.name} doit contenir une liste de compétences")
        for c in lot:
            for champ in ("id", "nom", "famille", "resume"):
                if not c.get(champ):
                    problemes.append(f"{f.name} : champ « {champ} » manquant dans {c.get('id', '?')}")
            if c.get("id") in ids:
                problemes.append(f"identifiant en double : {c.get('id')}")
            ids.add(c.get("id"))
            c.setdefault("lots", [])
            c.setdefault("controles", [])
            fiches.append(c)
    if problemes:
        for pr in problemes:
            print("  ✗", pr)
        raise SystemExit("registre de compétences invalide")
    return fiches


def lire(p: Path) -> str:
    if not p.exists():
        raise SystemExit(f"module manquant : {p}")
    return p.read_text(encoding="utf-8")


def assembler() -> str:
    head = lire(SRC / "head.html")
    style = lire(SRC / "style.css")
    body = lire(SRC / "body.html")

    morceaux = [
        head,
        "<style>\n",
        style,
        "\n</style>\n",
        body,
    ]

    fiches = competences()
    for chemin, desc in MODULES:
        code = lire(SRC / chemin).rstrip()
        if chemin == "js/skills.js":
            if "/*__COMPETENCES__*/" not in code:
                raise SystemExit("js/skills.js : marqueur /*__COMPETENCES__*/ absent")
            code = code.replace("/*__COMPETENCES__*/[]",
                                json.dumps(fiches, ensure_ascii=False, separators=(",", ":")))
        morceaux.append(f'<script>\n/* ===== {chemin} ===== */\n{code}\n</script>\n')

    morceaux.append("</body>\n</html>\n")
    html = "".join(morceaux)
    html = html.replace(
        "<!-- BatiChif autonome : généré par build.py — ouvrez ce fichier dans un navigateur -->",
        "<!-- BatiChif autonome — généré par build.py. Ouvrez ce fichier dans un navigateur. -->",
    )
    return html


def verifier(html: str) -> None:
    problemes = []
    for balise in ("<html", "</html>", "<body", "</body>", "</style>"):
        if balise not in html:
            problemes.append(f"balise absente : {balise}")
    for nom in ("App.skills", "App.audit", "App.core", "App.ui"):
        if nom not in html:
            problemes.append(f"module absent : {nom}")
    if html.count("<script") != html.count("</script>"):
        problemes.append("balises <script> non appariées")
    if problemes:
        for p in problemes:
            print("  ✗", p)
        raise SystemExit("assemblage invalide")
    print(f"  ✓ {len(html):,} caractères, "
          f"{html.count('<script')} blocs script, balises appariées")


def main() -> None:
    ap = argparse.ArgumentParser(description="Assemble BatiChif en fichier autonome")
    ap.add_argument("--check", action="store_true", help="vérifie l'assemblage")
    ap.add_argument("--out", default=str(DIST / "BatiChif.html"))
    args = ap.parse_args()

    DIST.mkdir(parents=True, exist_ok=True)
    html = assembler()
    sortie = Path(args.out)
    sortie.write_text(html, encoding="utf-8")
    print(f"écrit : {sortie} ({sortie.stat().st_size:,} octets)")
    if args.check:
        verifier(html)


if __name__ == "__main__":
    main()
