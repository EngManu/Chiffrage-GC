"""Interface en ligne de commande de l'agent economiste TCE.

Exemples :
  python -m agent_chiffrage --racine . --out out
  python -m agent_chiffrage --racine . --out out --llm llm        (avec AGENT_API_KEY)
  python -m agent_chiffrage --racine . --out out --llm offline    (sans reseau)
  python -m agent_chiffrage --dossier exemple_reel_creche --out out/creche
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import execution
from .core import num, pct


def construire_parseur() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Agent economiste TCE - chiffrage a partir d'un DCE")
    p.add_argument("--racine", default=".", help="racine du projet (contient data/ et src/)")
    p.add_argument("--out", default="out", help="dossier de sortie des livrables")
    p.add_argument("--dossier", default="exemple_dce",
                   help="dossier de donnees du projet sous data/ (ex. exemple_reel_creche)")
    p.add_argument("--llm", default="auto", choices=["auto", "llm", "offline"],
                   help="lecture du CCTP : auto (LLM si cle presente), llm, offline")
    p.add_argument("--quiet", action="store_true", help="n'affiche pas le deroule des etapes")
    return p


def main(argv: list[str] | None = None) -> int:
    args = construire_parseur().parse_args(argv)
    racine = Path(args.racine).resolve()
    dossier_out = (racine / args.out).resolve()
    execution_dossier = execution.executer_dossier(
        racine, args.dossier, mode_llm=args.llm, dossier_sortie=dossier_out,
        progress=(lambda nom, resume: print(f"  ... {nom} : {resume}") if not args.quiet else None))
    resultat = execution_dossier.resultat
    analyse = execution_dossier.analyse
    chemins = execution_dossier.chemins

    if not args.quiet:
        print("\n--- Synthese ---")
        print(f"  Lecture du CCTP          : {resultat.provider}")
        print(f"  Ouvrages extraits        : {len(resultat.ouvrages)}")
        print(f"  Lignes chiffrees         : {resultat.totaux['nb_lignes_chiffrees']}"
              f" / {resultat.totaux['nb_lignes']}")
        print(f"  Total HT chiffre         : {num(resultat.totaux['total_ht'], 0)} EUR")
        if resultat.prix_m2:
            print(f"  Ratio                    : {num(resultat.prix_m2, 0)} EUR/m2 de plancher")
        print(f"  Incertitude de phase     : +/- {num(resultat.projet.incertitude_pct, 1)} %")
        print("\n  Ventilation par lot :")
        for v in sorted(resultat.ventilation.values(), key=lambda x: x["lot"]):
            marqueur = "!" if v["nb_non_chiffrees"] else " "
            print(f"   {marqueur} lot {v['lot']} {v['libelle'][:38]:38s} "
                  f"{num(v['montant'], 0):>12s} EUR  {pct(v['part_pct']):>6s}")
        print(f"  Analyse documentaire     : {analyse.stats()['constats']} points "
              f"({analyse.stats()['bloquants']} bloquants, {analyse.stats()['majeurs']} majeurs), "
              f"{analyse.stats()['lignes_ajoutees']} ligne(s) inseree(s), "
              f"{analyse.stats()['lignes_non_couvertes']} non couverte(s)")
        if execution_dossier.variantes:
            for v in execution_dossier.variantes:
                print(f"  Variante {v.code:3s}            : {num(v.total_ht, 0):>10s} EUR "
                      f"({num(v.ecart_ht, 0)} EUR, {pct(v.ecart_pct)})")
        print("\n  Points a valider :")
        for a in resultat.alertes:
            print(f"   [{a.gravite:11s}] {a.code} {a.message[:96]}")
        print("\n  Livrables :")
        for c in chemins:
            try:
                affiche = c.relative_to(racine)
            except ValueError:      # sortie ecrite hors de la racine du projet (--out /tmp/...)
                affiche = c
            print(f"   - {affiche}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
