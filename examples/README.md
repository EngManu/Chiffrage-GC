# Exemples

| Fichier | Origine |
| --- | --- |
| `projet-demo.json` | Dossier de démonstration exporté depuis la plateforme (`💾 Projet`), une fois les compétences suggérées appliquées. 14 ouvrages, 211 m², 254 209 € HT. |

Utilisation en ligne de commande :

```bash
python3 ../scripts/batchif.py audit projet-demo.json
python3 ../scripts/batchif.py dqe projet-demo.json --csv dqe.csv
python3 ../scripts/batchif.py audit projet-demo.json --json rapport.json
```

Pour produire votre propre exemple : ouvrir `dist/BatiChif.html`, chiffrer un
projet, puis cliquer **💾 Projet** et enregistrer le JSON ici.
