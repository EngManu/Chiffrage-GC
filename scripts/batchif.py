#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BatiChif — outil en ligne de commande.

L'interface web n'est pas la seule façon d'utiliser le moteur : les mêmes
règles tournent ici, sans navigateur, pour un dossier JSON exporté depuis
l'onglet « Projet ».

    python3 scripts/batchif.py audit examples/projet-demo.json
    python3 scripts/batchif.py audit examples/projet-demo.json --json rapport.json
    python3 scripts/batchif.py dqe examples/projet-demo.json --csv dqe.csv
    python3 scripts/batchif.py prix --ds 1000 --fg 8 --benefice 5 --tva 20
    python3 scripts/batchif.py planning
    python3 scripts/batchif.py skills --liste
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from moteur import audit, planning, prix, quantites  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


def charger(chemin: str) -> dict:
    p = Path(chemin)
    if not p.exists():
        raise SystemExit(f"fichier introuvable : {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def cmd_audit(args) -> int:
    projet = charger(args.projet)
    res = audit.auditer(projet)
    print(f"Dossier : {projet.get('nom', '(sans nom)')}")
    print(f"Total HT {res['ht']:.2f} € · surface {res['surface']:.2f} m²")
    c = res["compte"]
    print(f"Score {res['score']}/100 — {res['mention']['note']} ({res['mention']['libelle']})")
    print(f"{c['bloquant']} bloquant(s), {c['majeur']} majeur(s), {c['mineur']} mineur(s)")
    print()
    for x in res["constats"]:
        print(f"[{x['gravite']:<9}] {x['categorie']} — {x['titre']}")
        if x["action"]:
            print(f"            → {x['action']}")
    if args.json:
        Path(args.json).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nRapport JSON : {args.json}")
    return 1 if c["bloquant"] else 0


def cmd_dqe(args) -> int:
    projet = charger(args.projet)
    lignes = []
    lots = {l.get("id"): l for l in projet.get("lots") or []}
    for o in projet.get("ouvrages") or []:
        lot = lots.get(o.get("lotId"), {})
        for l in o.get("lignes") or []:
            lignes.append([
                lot.get("code", ""), lot.get("nom", ""), o.get("designation", ""),
                l.get("ref", ""), l.get("designation", ""), l.get("unite", ""),
                l.get("qte", 0), l.get("pu", 0),
                round(float(l.get("qte") or 0) * float(l.get("pu") or 0), 2),
            ])
    total = sum(l[8] for l in lignes)
    entete = ["lot", "libelle_lot", "ouvrage", "ref", "designation", "unite", "qte", "pu_ht", "total_ht"]
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(entete)
            w.writerows(lignes)
            w.writerow(["", "", "", "", "TOTAL HT", "", "", "", round(total, 2)])
        print(f"DQE écrit : {args.csv} ({len(lignes)} lignes, total {total:.2f} € HT)")
        return 0
    print(";".join(entete))
    for l in lignes:
        print(";".join(str(v) for v in l))
    print(f"TOTAL HT;{total:.2f}")
    return 0


def cmd_prix(args) -> int:
    ds = prix.debourse_sec(args.fournitures, args.main_oeuvre, args.materiel, args.sous_traitance)
    if args.ds is not None:
        ds = args.ds
    pv = prix.prix_vente(ds, args.fg / 100, args.benefice / 100, args.aleas / 100)
    print(f"Déboursé sec           : {ds:>12,.2f} €")
    print(f"Prix de vente HT       : {pv:>12,.2f} €")
    print(f"Coefficient PV/DS      : {prix.coefficient(pv, ds):>12,.3f}")
    print(f"Marge sur prix de vente: {prix.marge_sur_vente(pv, ds) * 100:>11,.1f} %")
    print(f"TVA {args.tva} %             : {prix.tva(pv, args.tva / 100):>12,.2f} €")
    print(f"TTC                    : {prix.ttc(pv, args.tva / 100):>12,.2f} €")
    return 0


def cmd_metre(args) -> int:
    print("Exemple de métré — maison 10 × 8 m, H 2,60 m, 8 baies de 1,60 m²")
    s = quantites.surface_mur(2 * (10 + 8), 2.60, [1.6] * 8)
    print(f"  surface de murs nette : {s} m²")
    print(f"  blocs 20×20×50        : {quantites.nb_blocs(s, 0.50, 0.20)} U")
    print(f"  mortier               : {quantites.mortier_maconnerie(s)} m³")
    t = quantites.terrassement_rigole(2 * (10 + 8), 0.40, 0.60)
    print(f"  fouille en rigole     : {t['volume']} m³ (largeur {t['largeur_fouille']} m)")
    print(f"  évacuation foisonnée  : {quantites.volume_foisonne(t['volume'])} m³ "
          f"soit {quantites.tonnage(quantites.volume_foisonne(t['volume']))} t")
    r = quantites.surface_rampant(80, 30)
    print(f"  rampant à 30°         : {r} m² pour 80 m² projetés")
    return 0


def cmd_planning(args) -> int:
    taches = [
        {"id": "INSTALL", "duree": 3, "apres": []},
        {"id": "TERRASSEMENT", "duree": 4, "apres": ["INSTALL"]},
        {"id": "FONDATIONS", "duree": 6, "apres": ["TERRASSEMENT"]},
        {"id": "GROS-OEUVRE", "duree": 20, "apres": ["FONDATIONS"]},
        {"id": "CHARPENTE", "duree": 6, "apres": ["GROS-OEUVRE"]},
        {"id": "COUVERTURE", "duree": 7, "apres": ["CHARPENTE"]},
        {"id": "MENUISERIES", "duree": 5, "apres": ["COUVERTURE"]},
        {"id": "LOTS-TECH", "duree": 12, "apres": ["MENUISERIES"]},
        {"id": "FINITIONS", "duree": 10, "apres": ["LOTS-TECH"]},
        {"id": "RECEPTION", "duree": 2, "apres": ["FINITIONS"]},
    ]
    res = planning.chemin_critique(taches)
    print(f"Durée totale : {res['duree_totale']} jours ouvrés")
    print(f"Chemin critique : {' → '.join(res['critiques'])}")
    print()
    for tid, d in res["taches"].items():
        print(f"{tid:<14} durée {d['duree']:>3}  début {d['debut_tot']:>3}  fin {d['fin_tot']:>3}  marge {d['marge']:>3}")
    return 0


def cmd_skills(args) -> int:
    dossier = RACINE / "src" / "data" / "competences"
    fiches = []
    for f in sorted(dossier.glob("*.json")):
        fiches.extend(json.loads(f.read_text(encoding="utf-8")))
    if args.liste:
        for c in fiches:
            print(f"{c['id']:<30} {c['famille']:<28} lots {','.join(c.get('lots') or [])}")
        print(f"\n{len(fiches)} compétences")
        return 0
    for c in fiches:
        print(f"\n## {c['nom']} ({c['id']})\n{c['resume']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="BatiChif — ligne de commande")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("audit", help="auditer un dossier JSON")
    a.add_argument("projet")
    a.add_argument("--json", help="écrire le rapport complet en JSON")
    a.set_defaults(f=cmd_audit)

    d = sub.add_parser("dqe", help="exporter le DQE en CSV")
    d.add_argument("projet")
    d.add_argument("--csv", help="fichier de sortie")
    d.set_defaults(f=cmd_dqe)

    p = sub.add_parser("prix", help="calculer un prix de vente")
    p.add_argument("--ds", type=float, help="déboursé sec connu (€)")
    p.add_argument("--fournitures", type=float, default=0)
    p.add_argument("--main-oeuvre", type=float, default=0, dest="main_oeuvre")
    p.add_argument("--materiel", type=float, default=0)
    p.add_argument("--sous-traitance", type=float, default=0, dest="sous_traitance")
    p.add_argument("--fg", type=float, default=8, help="frais généraux en %%")
    p.add_argument("--benefice", type=float, default=5, help="bénéfice en %%")
    p.add_argument("--aleas", type=float, default=0, help="aléas en %%")
    p.add_argument("--tva", type=float, default=20)
    p.set_defaults(f=cmd_prix)

    m = sub.add_parser("metre", help="exemple de métré")
    m.set_defaults(f=cmd_metre)

    pl = sub.add_parser("planning", help="exemple de planning et chemin critique")
    pl.set_defaults(f=cmd_planning)

    s = sub.add_parser("skills", help="lister les compétences")
    s.add_argument("--liste", action="store_true")
    s.set_defaults(f=cmd_skills)

    args = ap.parse_args()
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
