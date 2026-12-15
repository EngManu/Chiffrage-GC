#!/usr/bin/env bash
# Execution complete du dossier reel : creche d'Arcis-sur-Aube, lot 02 facades.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier exemple_reel_creche \
    --out out/creche --llm offline "$@"
PYTHONPATH=src python3 tools/comparer_corrige.py
echo
echo "Livrables dans out/creche/ :"
ls -1 out/creche
