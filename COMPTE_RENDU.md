# Compte rendu : Atelier 5, conteneuriser et déployer LogiAI avec Docker

**Nom :** Anass ESSADEQ  **Groupe :** G4 (5IIR)
**Module :** Développement et déploiement d'applications intelligentes, Pr. Soukaina Gouraguine
**Dépôt GitHub :** https://github.com/anassessadeq025-ux/atelier4 (branche `atelier5`)
**Pull request :** voir la section 10

Environnement : Windows 11, Docker Desktop (moteur Linux WSL2), Docker 29.4.3, Python 3.11.9. `python -m pytest` : **58 tests, tous verts** avant de commencer.

---

## 1. Premier constat : ça ne marche que chez moi

| Ce que le projet suppose | Qui le garantit aujourd'hui |
|---|---|
| Python 3.11 et des bibliothèques compatibles avec `model.joblib` (scikit-learn, pandas…) | moi, avec `.venv` et `requirements.txt` |
| Le fichier `.env` avec les deux clés (`LOGIAI_API_KEY`, `LOGIAI_ADMIN_KEY`) | moi |
| Un modèle entraîné dans `models/` (et les données dans `data/`) | moi, avec `python -m logiai.dataset` puis `python -m logiai.train` |
| Deux terminaux : uvicorn (port 8000), puis `python -m http.server 5500` pour la page | moi |
| Les ports 8000 et 5500 libres, et le CORS réglé pour `localhost:5500` | moi |

> **Si je donne mon dossier à un camarade, il doit** installer la bonne version de Python, créer un venv, installer `requirements.txt`, générer les données et entraîner le modèle, créer son `.env`, puis lancer deux serveurs dans deux terminaux, et espérer que ses versions de bibliothèques chargent mon `model.joblib`.
>
> **Avec Docker**, il lui faut seulement Docker, son propre `.env`, et `docker compose up -d --build`.

---

## 2. Mes fichiers

### `.dockerignore`

```
.venv/
.venv_test/
venv/
.git/
.gitignore
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
build/
dist/
*.egg-info/
.env
.vscode/
.idea/
docs/
tests/
```

`data/` et `models/` ne sont pas exclus (l'API en a besoin) ; `.env` l'est : la clé ne peut pas finir dans l'image.

### `Dockerfile` (API)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY logiai/ ./logiai/
COPY data/ ./data/
COPY models/ ./models/
ENV LOGIAI_HOME=/app
EXPOSE 8000
CMD ["uvicorn", "logiai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Ordre : dépendances (couche lente, réutilisée par le cache) → code → données et modèle (qui changent à chaque entraînement).
`LOGIAI_HOME` : j'ai modifié `logiai/config.py` pour que la racine du projet la lise vraiment :
`ROOT = Path(os.getenv("LOGIAI_HOME") or Path(__file__).resolve().parent.parent)`.

### `nginx/default.conf`

```nginx
server {
    listen 80;
    server_name localhost;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://api:8000/;                 # TODO 1 : service "api", port 8000 ; le slash final retire /api/
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;     # TODO 2 : l'adresse du client
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### `web/Dockerfile`

```dockerfile
FROM nginx:alpine
COPY web/index.html /usr/share/nginx/html/index.html
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```

Le contexte de build est la racine du projet, d'où les chemins `web/` et `nginx/`.

### `web/index.html` : modifications

```js
const API_URL = "/api/v1/predict";   // chemin relatif : même origine que la page
```

En plus, la page gère maintenant les 502/504 renvoyés par Nginx quand l'API est arrêtée (le corps est du HTML, pas du JSON) et affiche « API injoignable derrière Nginx : le conteneur api est-il démarré ? ».

### `docker-compose.yml`

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: logiai-api
    ports:
      - "8001:8000"                # TODO 1 : hôte:conteneur
    env_file:
      - .env                       # TODO 2 : les clés, hors de l'image
    environment:
      LOGIAI_HOME: /app
    volumes:
      - ./models:/app/models       # TODO 3 : modèle et données montés depuis le disque
      - ./data:/app/data
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]  # TODO 4
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s

  web:
    build:
      context: .
      dockerfile: web/Dockerfile
    container_name: logiai-web
    ports:
      - "${WEB_PORT:-8080}:80"     # 8080 par défaut ; WEB_PORT=8081 dans .env si 8080 est déjà pris
    depends_on:                    # TODO 5 : attendre que l'API soit saine
      api:
        condition: service_healthy
```

> **Port 8080 chez moi.** Au premier `docker compose up`, le service web a échoué : `ports are not available: ... 0.0.0.0:8080: bind: Only one usage of each socket address`. `Get-NetTCPConnection -LocalPort 8080` montre que le port est pris par **Oracle (TNSLSNR)**. Plutôt que d'arrêter Oracle, le port est paramétrable : 8080 par défaut, `WEB_PORT=8081` dans mon `.env`. Les mesures ci-dessous sont donc sur **http://localhost:8081**.

---

## 3. Activité 1 : l'API seule dans un conteneur

```
docker build -t logiai:1.0 .            -> OK (≈ 30 s avec le cache de pip ; 1re tentative échouée sur un problème réseau pendant pip install, relancée)
docker images logiai                    -> logiai:1.0   767MB
docker run -d --name logiai-api-test -p 8001:8000 --env-file .env logiai:1.0
docker ps                               -> logiai-api-test   Up 4 seconds   0.0.0.0:8001->8000/tcp
curl.exe http://localhost:8001/health   -> {"status":"ok","model_loaded":true,"auth_configured":true}
```

Livraison de test (`livraison.json`) : `{"distance_km":120,"poids_kg":800,"heure_depart":17,"pluie_mm":12,"trafic_index":8,"nb_arrets":6,"type_vehicule":"camion"}`

| Requête sur le port 8001 | Code |
|---|---|
| `POST /v1/predict` sans clé | **401** |
| `POST /v1/predict` avec `X-API-Key` de mon `.env` | **200** : `{"probabilite_retard":0.8801,"alerte":true,"seuil":0.4,"model_version":"1.0"}` |

Le comportement de l'API n'a pas changé : seul l'endroit où elle tourne a changé.

### Trois expériences pour casser le conteneur

| # | Expérience | Prévu | Obtenu | Explication |
|---|---|---|---|---|
| 1 | **Sans `--env-file`** | `/health` répond, mais la clé est refusée | `/health` → `{"status":"ok","model_loaded":true,"auth_configured":false}` ; `/v1/predict` avec ma clé → **401** `Clé API invalide` | Le `.env` est sur mon disque mais pas dans l'image (exclu par `.dockerignore`) : sans `--env-file`, les variables `LOGIAI_*_KEY` n'existent pas dans le conteneur, aucune clé n'est configurée, donc aucune clé n'est valide. |
| 2 | **Sans `-p 8001:8000`** | `curl` échoue | `docker ps` → `Up`, ports `8000/tcp` (non publié) ; `curl localhost:8001/health` → **échec de connexion** (curl exit 7) | `EXPOSE` documente seulement le port ; sans `-p`, aucun port de Windows n'est relié au conteneur, donc rien n'écoute sur `localhost:8001`. |
| 3 | **uvicorn sur `127.0.0.1`** (image `logiai:test`, lancée avec `-p`) | échec malgré le port publié | `docker ps` → `0.0.0.0:8001->8000/tcp` ; `curl localhost:8001/health` → **réponse vide** (curl exit 52, code 000). Depuis l'intérieur (`docker exec … urlopen('http://127.0.0.1:8000/health')`) → 200 | Dans le conteneur, 127.0.0.1 est le conteneur lui-même : uvicorn n'accepte que les connexions internes, et le trafic redirigé par Docker (qui arrive sur l'interface réseau du conteneur) est refusé. Il faut écouter sur `0.0.0.0`. |

Après chaque expérience : `docker rm -f logiai-api-test`.

---

## 4. Sprint 1 : le chemin de `/api/v1/predict`, de la page à FastAPI

1. Le navigateur charge la page depuis `http://localhost:8081/` (Nginx, conteneur `logiai-web`).
2. La page appelle `fetch("/api/v1/predict")` : chemin relatif, donc **même hôte, même port** que la page → `http://localhost:8081/api/v1/predict`, avec l'en-tête `X-API-Key`.
3. Nginx reçoit la requête ; elle correspond à `location /api/`. `proxy_pass http://api:8000/` (avec le slash final) remplace `/api/` par `/` : la requête devient `/v1/predict`.
4. Nginx résout `api` grâce au DNS interne du réseau Docker de Compose, et l'envoie au conteneur `logiai-api` sur le port 8000, en transmettant `X-API-Key`, `Host`, `X-Real-IP` et `X-Forwarded-For`.
5. FastAPI vérifie la clé, prédit, répond en JSON ; Nginx renvoie la réponse au navigateur.

Le nom `api` n'existe que dans le réseau Docker : la page ne peut pas appeler `api:8000`, Windows ne sait pas le résoudre.

---

## 5. Sprint 2 : Docker Compose

```
docker compose config -q        -> OK
docker compose up -d --build
docker compose ps
  logiai-api | Up 22 seconds (healthy) | 0.0.0.0:8001->8000/tcp
  logiai-web | Up 3 seconds            | 0.0.0.0:8081->80/tcp
```

Compose a affiché `Container logiai-api Waiting` → `Healthy` → `Container logiai-web Starting` : la page ne démarre qu'une fois l'API saine.

### Test de bout en bout (étape 4)
- `http://localhost:8081` : page affichée (200) ; avec ma clé et une livraison, elle affiche une probabilité avec alerte (88,0 % pour la livraison ci-dessus).
- `http://localhost:8001/docs` : Swagger (200) ; `http://localhost:8001/health` : 200.

### Étape 5 : quatre requêtes par Nginx (`curl.exe`, port 8081)

| Requête | Code | Réponse |
|---|---|---|
| `GET /api/health` | **200** | `{"status":"ok","model_loaded":true,"auth_configured":true}` |
| `POST /api/v1/predict` sans clé | **401** | `Clé API manquante : envoyez l'en-tête X-API-Key.` |
| `POST /api/v1/predict` fausse clé | **401** | `Clé API invalide` |
| `POST /api/v1/predict` bonne clé | **200** | `{"probabilite_retard":0.8801,"alerte":true,...}` |

Les logs de l'API confirment que les requêtes arrivent bien via Nginx (IP 172.20.0.3 = conteneur web) :
```
logiai-api  | INFO: 172.20.0.3:52814 - "GET /health HTTP/1.1" 200 OK
logiai-api  | INFO: 172.20.0.3:52826 - "POST /v1/predict HTTP/1.1" 401 Unauthorized
logiai-api  | INFO: 172.20.0.3:52832 - "POST /v1/predict HTTP/1.1" 401 Unauthorized
logiai-api  | INFO: 172.20.0.3:52844 - "POST /v1/predict HTTP/1.1" 200 OK
```
Le healthcheck apparaît aussi : `127.0.0.1:… "GET /health HTTP/1.1" 200 OK` (exécuté **dans** le conteneur).

### Étape 6 : F12, onglet Network
La requête part vers **`http://localhost:8081/api/v1/predict`**, la même origine que la page. **Pas de requête OPTIONS préliminaire**, contrairement à l'Atelier 4 (page sur 5500 → API sur 8000 = deux origines → CORS). Ici page et API partagent la même origine (même schéma, hôte et port) : le navigateur n'a rien à faire autoriser. La clé reste visible dans l'en-tête `X-API-Key` de la requête.

### Étape 7 : `docker stats` (relevé au repos, après les tests)

| Conteneur | CPU | Mémoire | Réseau (entrée / sortie) | Processus (PIDS) |
|---|---|---|---|---|
| logiai-api | 0,15 % | 124,2 MiB / 7,6 GiB | 4,42 kB / 2,38 kB | 20 |
| logiai-web | 0,00 % | 7,7 MiB / 7,6 GiB | 6,36 kB / 12,3 kB | 9 |

(`docker stats` liste aussi d'autres conteneurs actifs de ma machine : c'est normal.)

### Étape 8 : casser puis réparer
`docker compose stop api`, puis envoi d'une livraison depuis la page :
- Nginx répond **504 Gateway Time-out** au premier essai (il attend l'API qui ne répond plus), puis **502 Bad Gateway** dans un second essai après recréation du conteneur web (connexion refusée, réponse immédiate en ≈ 3 s).
- Le corps est une page HTML d'erreur Nginx, pas du JSON. Avec le code de l'Atelier 4, `reponse.json()` échouait et la page affichait le vieux message « serveur sur le port 8000 / CORS ». **Correction** : la page affiche maintenant *« API injoignable derrière Nginx : le conteneur api est-il démarré ? (docker compose ps) »*.
- `docker compose start api` : après quelques secondes `/api/health` → 200, la page prédit de nouveau.

### Étape 9 : le volume
```
docker compose exec api ls -l /app/models
  model.joblib       3537  Nov 27 21:55
  model_info.json     367  Nov 27 21:55
```
Ce sont les fichiers de mon disque (mêmes dates que dans `models/` sous Windows) : le bind mount `./models:/app/models` **masque** la copie faite par `COPY` dans l'image. Un nouveau `model.joblib` entraîné sur Windows est donc vu sans reconstruire l'image (il suffit de `docker compose restart api`, car le modèle est chargé au démarrage). En revanche, un changement dans `logiai/` **n'est pas vu** : le code est copié dans l'image au build (pas de volume sur `logiai/`) ; il faut `docker compose up -d --build`.

---

## 6. Décisions : ADR 004
Voir [`docs/adr/004-docker.md`](docs/adr/004-docker.md) : modèle copié dans l'image **et** monté en volume ; ports 8080 (page) **et** 8001 (API) publiés en développement, 8080 seul en production.

---

## 7. Cinq questions de compréhension

1. **Quelle différence entre une image et un conteneur ?**
   L'image est un modèle figé, en couches en lecture seule (Python, bibliothèques, code, données, modèle). Le conteneur est un processus isolé créé à partir de l'image, avec une fine couche inscriptible éphémère. On peut lancer plusieurs conteneurs depuis la même image ; supprimer un conteneur ne supprime pas l'image.

2. **Pourquoi le navigateur appelle-t-il `/api/v1/predict` et non `api:8000` ?**
   Le nom `api` n'est résolu que par le DNS interne du réseau Docker ; le navigateur tourne sur Windows et ne le connaît pas. Avec un chemin relatif, il appelle la même origine que la page (Nginx), qui relaie vers `api:8000`. Bonus : même origine, donc pas de CORS.

3. **Pourquoi `depends_on` seul ne suffit-il pas, et que change `service_healthy` ?**
   `depends_on` seul garantit l'ordre de **démarrage** des conteneurs, pas que l'API soit **prête** (modèle chargé, uvicorn à l'écoute). Avec `condition: service_healthy`, Compose attend que le healthcheck de l'API réussisse avant de démarrer le service web.

4. **Pourquoi `/health` doit-il rester public ?**
   Le healthcheck appelle `/health` sans clé ; s'il était protégé, il recevrait 401, l'API ne serait jamais `healthy` et le service web ne démarrerait jamais.

5. **Pourquoi `.env` n'est-il jamais copié dans l'image, et comment les clés arrivent-elles quand même ?**
   Une image se partage et se pousse sur un registre : toute clé copiée dedans serait lisible par quiconque a l'image (`docker history`, `docker run … cat`). `.env` est exclu par `.dockerignore` (et par `.gitignore`) et transmis à l'**exécution** : `--env-file .env` ou `env_file:` dans Compose. L'expérience 1 le prouve : sans lui, `auth_configured: false` et 401.

---

## 8. Critères de réussite

- [x] l'image de l'API se construit sans erreur (`logiai:1.0`, 767 MB)
- [x] `.env` n'est ni dans l'image (`.dockerignore`) ni dans Git (`.gitignore`, vérifié avec `git status`)
- [x] sans clé 401, avec la bonne clé 200 (port 8001 et via Nginx)
- [x] `/health` reste public et l'API est `healthy` dans `docker compose ps`
- [x] la page prédit par Nginx (port 8080, ou 8081 chez moi à cause d'Oracle)
- [x] les trois expériences et l'arrêt de l'API sont expliqués
- [x] `python -m pytest` : 58 tests verts
- [ ] pull request fusionnée et tag `tp5` (voir section 10)

---

## 9. Pour aller plus loin : ce qui resterait insuffisant en production

- L'API tourne en **root** dans le conteneur (pas d'instruction `USER`).
- L'image (767 MB) embarque `pytest` et `httpx` : séparer dépendances de test et d'exécution.
- Le port **8001** est publié : en production, ne publier que la page (8080) et laisser l'API joignable uniquement par Nginx.
- Clés de démonstration courtes : les remplacer par des clés longues et aléatoires (`python -c "import secrets; print(secrets.token_urlsafe(32))"`).
- Pas de **HTTPS** : la clé circule en clair ; il faudrait TLS dans Nginx.
- La clé tapée dans la page reste visible dans F12 : le reverse proxy n'est pas une protection.

---

## 10. Rendu

- Dépôt : https://github.com/anassessadeq025-ux/atelier4
- Branche : `atelier5`, commit « Atelier 5 : Docker, Nginx et Compose »
- Pull request : https://github.com/anassessadeq025-ux/atelier4/pulls
- Tag : `tp5`

### Lancer le projet (relecteur)
```
python -m logiai.dataset && python -m logiai.train   # une fois (modèle et données ne sont pas dans Git)
copy .env.example .env                               # puis choisir ses clés
docker compose up -d --build
# page : http://localhost:8080   API : http://localhost:8001/docs
```
