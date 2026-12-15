#!/usr/bin/env bash
# Publie ce dépôt sur https://github.com/EngManu/Chiffrage-GC.git
#
#   GITHUB_TOKEN=ghp_xxxxxxxx bash tools/publier_github.sh
#
# Le jeton (Personal Access Token, portée « repo ») n'est écrit ni dans .git/config,
# ni dans l'historique du shell : il est passé à git par un assistant d'identification
# éphémère, le temps de la commande.
set -euo pipefail

REMOTE="${REMOTE:-origin}"
BRANCHE="${BRANCHE:-main}"
JETON="${GITHUB_TOKEN:-${1:-}}"

if [ -z "${JETON}" ]; then
  cat >&2 <<'MSG'
Jeton manquant.

1. GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
   → Generate new token, portée « repo » (ou fine-grained : accès « Contents: read and write »
   sur EngManu/Chiffrage-GC).
2. Relancez :
     GITHUB_TOKEN=ghp_xxx bash tools/publier_github.sh

Sans jeton, la même chose est possible depuis un poste déjà authentifié :
     git push -u origin main
MSG
  exit 2
fi

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "à lancer depuis le dépôt" >&2; exit 2; }

if ! git remote get-url "${REMOTE}" >/dev/null 2>&1; then
  git remote add "${REMOTE}" https://github.com/EngManu/Chiffrage-GC.git
fi

echo "→ envoi de la branche ${BRANCHE} vers $(git remote get-url "${REMOTE}")"
export GITHUB_TOKEN="${JETON}"
if ! git -c credential.helper= \
        -c credential.helper='!f() { echo username=x-access-token; echo "password=${GITHUB_TOKEN}"; }; f' \
        push -u "${REMOTE}" "${BRANCHE}"; then
  cat >&2 <<'MSG'

Envoi refusé. Deux causes possibles :
- le jeton n'a pas la portée « repo » (ou l'accès « Contents: write ») ;
- le dépôt distant contient déjà des commits (README créé sur GitHub) :
      git pull --rebase origin main && bash tools/publier_github.sh
MSG
  exit 1
fi

echo "→ publié : https://github.com/EngManu/Chiffrage-GC"
echo "  Pages (facultatif) : Settings → Pages → Deploy from a branch → main / (root)"
