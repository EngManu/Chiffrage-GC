"""Agent economiste TCE : chiffrage tous corps d'etat a partir d'un DCE.

Pipeline : ingestion -> decomposition du CCTP -> cadre de lots -> rapprochement -> metre ->
chiffrage -> controles -> livrables.
Le metre, le chiffrage et les controles sont deterministes ; le LLM n'intervient que
sur la lecture semantique du CCTP, et reste optionnel.
"""
__version__ = "0.10.0"
