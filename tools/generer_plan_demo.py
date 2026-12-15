"""Fabrique le plan de démonstration (fictif) utilisé par l'outil de relevé.

    PYTHONPATH=src python3 tools/generer_plan_demo.py

Le plan est dessiné localement (PyMuPDF) : aucun plan réel n'est redistribué.
"""
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from agent_chiffrage import plans  # noqa: E402

if __name__ == "__main__":
    cible = plans.generer_plan_demo(RACINE / "data" / "exemple_reel_creche" / "plans"
                                    / "plan_rdc_demo.pdf")
    print(f"plan de démonstration écrit : {cible} ({cible.stat().st_size} octets)")
