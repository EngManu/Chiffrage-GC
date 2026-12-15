# -*- coding: utf-8 -*-
"""Moteur de calcul déterministe de BatiChif.

Les skills apportent la méthode ; ce paquet apporte l'arithmétique.
Tout est sans dépendance, testable, et reproduit les formules décrites dans
`src/data/competences/*.json`.
"""
from . import quantites, prix, planning, audit  # noqa: F401

__all__ = ["quantites", "prix", "planning", "audit"]
__version__ = "1.0.0"
