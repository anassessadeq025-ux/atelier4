# ADR 004 : conteneuriser LogiAI avec Docker et Compose

- **Statut :** accepté
- **Date :** 2026-11-27
- **Auteur :** Anass Essadeq (G4)

## Contexte

LogiAI ne tournait que sur ma machine : il fallait la bonne version de Python et des bibliothèques (.venv), un `.env`, un modèle entraîné dans `models/` et deux terminaux (uvicorn + `http.server 5500`). On empaquette l'API dans une image `logiai:1.0`, la page dans une image Nginx qui relaie `/api/`, et `docker compose up -d --build` démarre l'ensemble.

## Décision 1 : le modèle est copié dans l'image ET monté en volume

Le `Dockerfile` fait `COPY models/ ./models/` (et `COPY data/`), et `docker-compose.yml` monte `./models:/app/models` et `./data:/app/data`.

- **Avec Compose (développement, TP)** le volume gagne : il masque le contenu de l'image. Après `python -m logiai.train` sur Windows, le nouveau `model.joblib` est vu par le conteneur ; un `docker compose restart api` suffit (le modèle est chargé au démarrage, dans `lifespan`). Pas de rebuild de 3 minutes.
- **L'image seule (`docker run logiai:1.0`)** reste autonome : elle contient un modèle qui marche, sans dépendre d'un dossier de l'hôte.

**Ce que l'autre option ferait perdre :**
- *COPY seul* : chaque réentraînement exigerait de reconstruire l'image (`--build`), et une image oubliée continuerait à servir l'ancien modèle sans le dire.
- *Volume seul* : l'image ne serait plus transportable ; sur une machine sans `models/`, l'API démarrerait avec `model_loaded: false` et répondrait 503.

Limite assumée : avec le volume, la version du modèle servie dépend du disque, pas du tag d'image. En production on figerait le modèle dans une image versionnée (`logiai:1.1`) au lieu du bind mount.

## Décision 2 : ports publiés : 8080 (page) et aussi 8001 (API)

On publie `8080:80` pour Nginx et `8001:8000` pour l'API.

- **Pourquoi garder 8001 :** pour le TP et le débogage : `/docs` (Swagger), `/health` et les tests `curl` directs sur l'API, sans passer par Nginx. Le healthcheck, lui, n'en a pas besoin (il s'exécute dans le conteneur, sur 127.0.0.1:8000).
- **Ce que publier 8001 fait perdre :** un visiteur qui contourne Nginx atteint l'API directement : `/docs` décrit tout le contrat et `/v1/*` reste attaquable. Toute règle future posée dans Nginx (limitation de débit, journalisation, filtrage, TLS) est contournée. La clé API reste la seule protection : le reverse proxy n'en est pas une.
- **Ce que publier 8080 seul ferait perdre :** l'accès direct à Swagger et à l'API pour tester ; il faudrait passer par `docker compose exec` ou par `/api/docs` via Nginx.

**Choix :** 8080 + 8001 en développement. En production : 8080 seul (retirer `ports:` du service `api`, qui reste joignable par Nginx via le réseau Docker sous le nom `api`).

## Note : port de la page sur ma machine

Sur mon PC le port 8080 est déjà pris par Oracle (processus `TNSLSNR`). Le fichier Compose publie donc `${WEB_PORT:-8080}:80` : 8080 par défaut, comme demandé, et `WEB_PORT=8081` dans mon `.env` local. Un relecteur sans Oracle n'a rien à changer.

## Conséquences

- Une commande démarre tout : `docker compose up -d --build`. La page attend que l'API soit `healthy` (`depends_on` + `condition: service_healthy`).
- `.env` n'est ni dans l'image (`.dockerignore`) ni dans Git (`.gitignore`) ; il est transmis à l'exécution par `env_file`.
- Docker n'entraîne pas le modèle : `python -m logiai.train` reste nécessaire avant le premier build (sinon `COPY models/ : not found`).
