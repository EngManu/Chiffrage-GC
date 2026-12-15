"""Adaptateur LLM - optionnel, jamais obligatoire pour faire tourner l'agent.

Deux implementations :
  * HeuristiqueProvider : aucun appel reseau, lecture deterministe des CCTP
    (utilisee en CI, en demonstration et comme repli si l'API est indisponible) ;
  * OpenAICompatibleProvider : appel /chat/completions avec sortie JSON imposee,
    compatible OpenAI, Mistral, vLLM, Ollama, Azure OpenAI...

Le LLM n'intervient QUE sur la lecture semantique du CCTP. Le metre, le chiffrage et
les controles restent deterministes : c'est ce qui rend le resultat auditable.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Protocol

PROMPT_LECTURE_CCTP = """Tu es economiste de la construction. Tu lis un CCTP et tu en
extrais les ouvrages elementaires, sans rien inventer.

Regles :
- Un ouvrage = une ligne chiffrable de DPGF, avec une unite de mesurage unique.
- Si une unite n'est pas explicite, deduis-la de la regle de mesurage et signale-le.
- Si un article est un renvoi, une clause ou une prescription generale non chiffrable,
  ignore-le.
- Ne complete JAMAIS une quantite ni un prix : tu n'as pas les plans.
- Reponds uniquement en JSON.

Format attendu :
{"ouvrages": [{"ref_cctp": "2.1", "designation": "...", "unite": "m2",
               "mode_mesurage": "...", "confiance": 0.0}]}

CCTP (lot {lot}) :
---
{texte}
---
"""


class LLMProvider(Protocol):
    nom: str

    def lire_cctp(self, texte: str, lot: str) -> list[dict] | None:
        """Retourne une liste d'ouvrages bruts, ou None si le provider n'intervient pas."""


@dataclass
class HeuristiqueProvider:
    """Aucun appel reseau : la lecture est faite par le parseur deterministe."""

    nom: str = "heuristique (sans LLM)"

    def lire_cctp(self, texte: str, lot: str) -> list[dict] | None:
        return None


class OpenAICompatibleProvider:
    """Appel HTTP minimal, sans SDK, compatible /chat/completions."""

    nom = "llm:openai-compatible"

    def __init__(self, modele: str | None = None, base_url: str | None = None,
                 cle_api: str | None = None, timeout: int = 60) -> None:
        self.modele = modele or os.environ.get("AGENT_MODEL", "gpt-4.1-mini")
        self.base_url = (base_url or os.environ.get("AGENT_BASE_URL",
                         "https://api.openai.com/v1")).rstrip("/")
        self.cle_api = cle_api or os.environ.get("AGENT_API_KEY", "")
        self.timeout = timeout
        self.appels = 0
        self.tokens = 0
        self.latence_s = 0.0

    def disponible(self) -> bool:
        return bool(self.cle_api)

    def lire_cctp(self, texte: str, lot: str) -> list[dict] | None:
        import requests  # import tardif : le mode heuristique n'en a pas besoin

        prompt = PROMPT_LECTURE_CCTP.format(lot=lot, texte=texte[:24000])
        debut = time.time()
        for tentative in range(3):
            try:
                reponse = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.cle_api}",
                             "Content-Type": "application/json"},
                    json={
                        "model": self.modele,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": "Tu produis du JSON strict."},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    timeout=self.timeout,
                )
                if reponse.status_code == 429 or reponse.status_code >= 500:
                    time.sleep(2 ** tentative)
                    continue
                reponse.raise_for_status()
                charge = reponse.json()
                self.appels += 1
                self.latence_s += time.time() - debut
                self.tokens += int(charge.get("usage", {}).get("total_tokens", 0) or 0)
                contenu = charge["choices"][0]["message"]["content"]
                return json.loads(contenu).get("ouvrages", [])
            except Exception:  # noqa: BLE001 - l'agent doit continuer sans LLM
                if tentative == 2:
                    return None
                time.sleep(2 ** tentative)
        return None


def creer_provider(mode: str = "auto") -> object:
    """mode : 'auto' | 'llm' | 'offline'."""
    if mode == "offline":
        return HeuristiqueProvider()
    candidat = OpenAICompatibleProvider()
    if mode in {"auto", "llm"} and candidat.disponible():
        return candidat
    return HeuristiqueProvider()
