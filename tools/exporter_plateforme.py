"""Exporte la plateforme de réponse à un DCE en un seul fichier HTML autonome.

    PYTHONPATH=src python3 tools/exporter_plateforme.py
    PYTHONPATH=src python3 tools/exporter_plateforme.py --out out/plateforme
    PYTHONPATH=src python3 tools/exporter_plateforme.py --dossier demo_sans_lots

Le fichier produit ne contient aucune ressource externe : styles, script et données sont
dans la page. Il s'ouvre par double-clic, se lit hors réseau et s'imprime.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from agent_chiffrage import plateforme  # noqa: E402


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--racine", default=str(RACINE))
    analyseur.add_argument("--out", default=str(RACINE / "out" / "plateforme"))
    analyseur.add_argument("--llm", default="offline", choices=["offline", "auto", "llm"])
    analyseur.add_argument("--dossier", default="",
                           help="un seul dossier (par défaut : les trois démonstrations)")
    arguments = analyseur.parse_args()

    racine = Path(arguments.racine).resolve()
    sortie = Path(arguments.out)
    if arguments.dossier:
        definition = next((d for d in plateforme.DOSSIERS_PLATEFORME
                           if d["cle"] == arguments.dossier), None)
        if definition is None:
            definition = {"cle": arguments.dossier, "libelle": arguments.dossier,
                          "note": "dossier choisi en ligne de commande"}
        dossiers = [definition]
        nom = f"plateforme_dce_{arguments.dossier}.html"
    else:
        dossiers = plateforme.DOSSIERS_PLATEFORME
        nom = "plateforme_dce.html"

    charge = plateforme.construire(racine, dossiers, mode_llm=arguments.llm)
    chemin = plateforme.ecrire_html(sortie / nom, charge)
    octets = chemin.stat().st_size
    print(f"Plateforme écrite : {chemin} ({octets / 1024:.0f} Ko)")
    for jeu in charge["dossiers"]:
        metre = jeu.get("metre") or {}
        print(f"  - {jeu['cle']:<22} {len(jeu['constats']):>3} constat(s) · "
              f"{len(jeu['dpgf']):>3} ligne(s) · {jeu['total_ht']:>12,.2f} € HT · "
              f"{len(jeu['livrables'])} livrable(s) · "
              f"{(metre.get('validation') or {}).get('total', 0)} grandeur(s) de métré")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
