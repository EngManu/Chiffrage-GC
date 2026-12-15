"""Génère la page HTML autonome de visualisation (plusieurs dossiers).

    PYTHONPATH=src python3 tools/exporter_visualisation.py
    # -> out/visualisation/rapport_interactif.html

La page embarque les résultats de quatre exécutions réelles du dépôt : la crèche
d'Arcis-sur-Aube (dossier réel, DPGF complète, deux variantes), le dossier
volontairement incomplet (deux lignes insérées, une non couverte) le dossier
générique 30 logements (14 lots, 57 ouvrages) et un dossier sans aucun découpage en lots
(nomenclature 0 à 17 appliquée). Aucune ressource externe.
"""
from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from agent_chiffrage import rapport_interactif  # noqa: E402

DOSSIERS = [
    {"cle": "creche", "dossier": "exemple_reel_creche",
     "libelle": "Crèche d'Arcis-sur-Aube — lot 02 façades",
     "note": "Dossier réel Éduscol : les 8 quantités du corrigé sont retrouvées, aucune ligne "
             "insérée, deux variantes présentées."},
    {"cle": "incomplet", "dossier": "demo_dce_incomplet",
     "libelle": "Dossier incomplet — démonstration des lignes insérées",
     "note": "DPGF volontairement incomplète : deux articles du CCTP absents de la DPGF sont "
             "insérés et surlignés, une ligne de DPGF reste sans article."},
    {"cle": "sans_lots", "dossier": "demo_sans_lots",
     "libelle": "Groupe scolaire — CCTP livré sans découpage en lots",
     "note": "CCTP unique sans titre de lot et DPGF sans colonne lot : l'agent applique la "
             "nomenclature de référence 0 à 17, un article reste « à rattacher »."},
    {"cle": "generique", "dossier": "exemple_dce",
     "libelle": "30 logements + process CU/ECS — dossier générique",
     "note": "14 lots, 57 ouvrages, anomalies volontaires : ECS sans volume, écart d'ITE, prix "
             "de process non documentés."},
]


def main() -> int:
    sortie = RACINE / "out" / "visualisation"
    jeux = []
    for definition in DOSSIERS:
        print(f"  exécution : {definition['dossier']}")
        execution = __import__("agent_chiffrage.execution", fromlist=["executer_dossier"])
        resultat = execution.executer_dossier(
            RACINE, definition["dossier"], mode_llm="offline",
            dossier_sortie=RACINE / "out" / definition["dossier"])
        jeux.append(rapport_interactif.construire_jeu(
            definition["cle"], definition["libelle"], definition["note"], resultat))

    chemin = rapport_interactif.ecrire_html(sortie / "rapport_interactif.html", jeux)
    taille = chemin.stat().st_size / 1024
    print(f"\nécrit : {chemin.relative_to(RACINE)} ({taille:.0f} Ko)")
    for jeu in jeux:
        analyse = jeu["analyse"]
        print(f"  - {jeu['libelle'][:52]:52s} {jeu['total_ht']:>12,.2f} € "
              f"| {analyse['constats']:>3} constats | {analyse['lignes_ajoutees']} ligne(s) "
              f"insérée(s) | {len(jeu['variantes_detail'])} variante(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
