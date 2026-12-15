"""Construit l'archive de livraison du prototype (source + donnees + livrables).

    PYTHONPATH=src python3 tools/paqueter_livraison.py            # version lue dans __init__
    PYTHONPATH=src python3 tools/paqueter_livraison.py --version v0.4

Le zip contient le code executable, les jeux de donnees (dont `demo_sans_lots`), les
tests, la specification et la page HTML autonome. Aucun fichier genere n'est necessaire
pour rejouer les dossiers : `tools/run_exemple_creche.sh` régénère tout.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from agent_chiffrage import __version__  # noqa: E402

INCLUS = ["src", "tests", "tools", "docs", "data"]
EXCLUS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
EXCLUS_FICHIERS = {".DS_Store", "Thumbs.db"}
A_LA_RACINE = ["README.md", "DEMARRAGE.md", "requirements.txt"]
LIVRABLES_CABLES = [
    ("out/creche/DPGF_chiffree.xlsx", "livrables/creche/DPGF_chiffree.xlsx"),
    ("out/creche/DPGF_chiffree_valeurs.xlsx", "livrables/creche/DPGF_chiffree_valeurs.xlsx"),
    ("out/creche/rapport_agent.html", "livrables/creche/rapport_agent.html"),
    ("out/creche/comparaison_avec_le_corrige.md", "livrables/creche/comparaison_avec_le_corrige.md"),
    ("out/creche/verification_classeur.md", "livrables/creche/verification_classeur.md"),
    ("out/demo_sans_lots/DPGF_chiffree.xlsx", "livrables/demo_sans_lots/DPGF_chiffree.xlsx"),
    ("out/demo_sans_lots/rapport_agent.html", "livrables/demo_sans_lots/rapport_agent.html"),
    ("out/visualisation/rapport_interactif.html", "rapport_interactif.html"),
    ("out/plateforme/plateforme_dce.html", "plateforme_dce.html"),
    ("out/plateforme/00_LISEZ-MOI.md", "plateforme_LISEZ-MOI.md"),
]


def _ajouter(zf: zipfile.ZipFile, chemin: Path, nom: str) -> None:
    zf.write(chemin, nom)


def captures_a_garder() -> set[str]:
    """Seules les captures de la dernière version entrent dans l'archive."""
    base = RACINE / "docs" / "captures"
    if not base.is_dir():
        return set()
    # la plus récente : le tri alphabétique plaçait v0.10 avant v0.9
    versions = [p for p in base.iterdir() if p.is_dir()]
    if not versions:
        return set()
    recente = max(versions, key=lambda p: p.stat().st_mtime)
    return {recente.name}


def construire(version: str) -> Path:
    sortie = RACINE / "out" / "creche" / f"agent_chiffrage_prototype_{version}.zip"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    ajoutes = 0
    garder = captures_a_garder()
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as zf:
        for dossier in INCLUS:
            base = RACINE / dossier
            if not base.exists():
                continue
            for chemin in sorted(base.rglob("*")):
                if any(part in EXCLUS for part in chemin.parts):
                    continue
                if chemin.is_dir() or chemin.name in EXCLUS_FICHIERS:
                    continue
                relatif = chemin.relative_to(RACINE)
                if (len(relatif.parts) > 2 and relatif.parts[0] == "docs"
                        and relatif.parts[1] == "captures"
                        and relatif.parts[2] not in garder):
                    continue          # les captures des versions passées restent au dépôt
                _ajouter(zf, chemin, str(chemin.relative_to(RACINE)))
                ajoutes += 1
        for nom in A_LA_RACINE:
            chemin = RACINE / nom
            if chemin.exists():
                _ajouter(zf, chemin, nom)
                ajoutes += 1
        for source, cible in LIVRABLES_CABLES:
            chemin = RACINE / source
            if chemin.exists():
                _ajouter(zf, chemin, cible)
                ajoutes += 1
    taille = sortie.stat().st_size / 1024
    print(f"{ajoutes} fichiers -> {sortie.relative_to(RACINE)} ({taille:.0f} Ko)")
    return sortie


def main() -> int:
    analyseur = argparse.ArgumentParser(description="Archive de livraison du prototype")
    analyseur.add_argument("--version", default=__version__)
    arguments = analyseur.parse_args()
    construire(arguments.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
