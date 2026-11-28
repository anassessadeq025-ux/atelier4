# LogiAI, Atelier 5 : conteneuriser et déployer avec Docker

Auteur : Anass ESSADEQ (5IIR, G4). Compte rendu : [COMPTE_RENDU.md](COMPTE_RENDU.md). Décisions : [docs/adr/004-docker.md](docs/adr/004-docker.md).

## Lancer avec Docker (une commande)

    python -m logiai.dataset && python -m logiai.train    # une fois : données et modèle ne sont pas dans Git
    copy .env.example .env                                # puis choisissez vos clés
    docker compose up -d --build
    docker compose ps                                     # logiai-api doit être "healthy"

- Page : http://localhost:8080 (Nginx, qui relaie /api/ vers l'API)
- API  : http://localhost:8001/docs et /health
- Port 8080 déjà pris ? Ajoutez `WEB_PORT=8081` dans `.env`.
- Arrêter : `docker compose stop` ; supprimer conteneurs et réseau : `docker compose down`.

---

# LogiAI : starter de la séance « Tester, sécuriser et appeler l'API »

Suite du TP précédent : l'API LogiAI existe. Aujourd'hui vous la testez pour la casser, vous la protégez par une clé, puis une page web l'appelle.

## Installation (une fois)

    python -m venv .venv
    .venv\Scripts\activate.bat        # Windows cmd  (PowerShell : .venv\Scripts\Activate.ps1)
    source .venv/bin/activate         # macOS / Linux
    pip install -r requirements.txt
    python -m logiai.dataset
    python -m logiai.train

## Vos clés (fichier .env, jamais dans Git)

    copy .env.example .env            # macOS / Linux : cp .env.example .env
    # puis ouvrez .env et choisissez vos deux clés

## Lancer

    python -m uvicorn logiai.api.main:app --reload          # l'API, port 8000
    python -m http.server 5500 --directory web              # la page web, dans un 2e terminal
    # ouvrez http://localhost:5500

## Tester

    python -m pytest

## Où sont les trous (cherchez les TODO)

- `logiai/api/security.py` : deux fonctions à écrire
- `logiai/api/main.py` : protéger deux routes, ajouter le CORS
- `tests/test_casser.py` (4 cas à ajouter), `tests/test_limites.py` (cas limites à compléter), `tests/test_securite.py` (tests à écrire : ils échouent tant qu'ils ne sont pas écrits)
- `docs/adr/003-securite.md` : deux décisions à justifier
- `web/index.html` : le fetch et trois améliorations d'ergonomie
- Le projet contient **2 bugs volontaires** : vos tests doivent les trouver.
