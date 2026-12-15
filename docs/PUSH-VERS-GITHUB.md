# Publier BatiChif sur GitHub

Le dépôt est déjà initialisé (branche `main`, commits prêts) et le dépôt
distant est configuré :

```bash
git remote -v
# origin  https://github.com/eungwepe-byte/BatiChif.git (fetch)
# origin  https://github.com/eungwepe-byte/BatiChif.git (push)
```

Il ne reste donc qu'à s'authentifier et pousser. Aucun compte GitHub n'est
connecté à cette conversation : la publication se fait par une commande à
lancer chez vous, ci-dessous.

## Option A — pousser vers le dépôt déjà configuré

```bash
cd "Agent IA/BatiChif"

# 1. s'authentifier (une fois par machine)
gh auth login

# 2. pousser la branche main vers origin
git push -u origin main
```

Si le dépôt distant est vide, c'est suffisant. S'il contient déjà un README
créé par GitHub, récupérez-le d'abord :

```bash
git pull --rebase origin main && git push -u origin main
```

## Option A bis — créer le dépôt et pousser en une commande

```bash
gh repo create BatiChif --public --source=. --remote=origin --push
```

Remplacez `--public` par `--private` pour un dépôt privé.

## Option B — dépôt créé à la main sur github.com

1. Créer un dépôt vide nommé **BatiChif** (sans README, sans .gitignore :
   ils existent déjà ici).
2. Puis :

```bash
cd "Agent IA/BatiChif"
git remote add origin https://github.com/<votre-compte>/BatiChif.git
git branch -M main
git push -u origin main
```

En SSH :

```bash
git remote add origin git@github.com:<votre-compte>/BatiChif.git
git push -u origin main
```

## Option C — sans ligne de commande

Créer le dépôt vide sur github.com, puis *Add file → Upload files* : glisser le
contenu du dossier **sauf** `.git/`. Le fichier `dist/BatiChif.html` fait 2 Mo,
ce qui passe sans difficulté par l'interface web.

---

## Après la publication

### 1. Vérifier que la CI passe

`.github/workflows/ci.yml` s'exécute à chaque push : assemblage, validation des
skills, tests. Onglet **Actions** du dépôt.

### 2. Vérifier le rendu du fichier autonome

`dist/BatiChif.html` est un fichier de 2 Mo. GitHub ne le prévisualise pas, mais
il se télécharge et s'ouvre d'un double-clic. Pour une démonstration en ligne,
activer **GitHub Pages** :

*Settings → Pages → Source : Deploy from a branch → main / root*, puis déplacer
(ou copier) le fichier à la racine en `index.html` :

```bash
cp dist/BatiChif.html index.html
git add index.html && git commit -m "démo GitHub Pages" && git push
```

L'application sera servie sur `https://<compte>.github.io/BatiChif/`.

### 3. Sujets et description du dépôt

```
Description : Métré, chiffrage, audit et planning BTP — plateforme autonome,
27 compétences métier au format Agent Skills, moteur de calcul Python testé.

Tags : btp, construction, estimating, metré, chiffrage, dqe, dpgf, planning,
agent-skills, python, javascript, offline, france, dtu
```

### 4. Installer les skills chez vous (facultatif)

```bash
# dans un dépôt de travail, pour Claude Code / Copilot / Cursor / Codex
mkdir -p .agents/skills && cp -R "Agent IA/BatiChif/skills"/* .agents/skills/
```

## Si un jour vous voulez pousser depuis une session comme celle-ci

Il faut un jeton *fine-grained* limité au dépôt concerné (permission
*Contents : read & write*), exporté en variable d'environnement, par exemple :

```bash
GITHUB_TOKEN=github_pat_xxx
git remote add origin https://x-access-token:$GITHUB_TOKEN@github.com/<compte>/BatiChif.git
```

Ne jamais coller un jeton dans un fichier versionné, ni dans un README, ni dans
un commit — et le révoquer après usage.
