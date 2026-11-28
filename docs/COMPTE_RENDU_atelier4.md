# Compte rendu : tester, sécuriser et appeler l'API LogiAI

**Noms :** ............................  **Groupe :** ........

> Les passages marqués ✏️ sont à vérifier ou à compléter par vous (capture, sortie de terminal, lien) : ils dépendent de ce que VOUS observez sur votre machine.

## 1. État des lieux (bloc 1)
- Code obtenu en appelant `/v1/predict` **sans clé** (avant toute modification) : **200** (réponse JSON avec `probabilite_retard`, `alerte`, `seuil`, `model_version`). ✏️ joindre la capture du `curl.exe` et de la branche `tp-securite` sur GitHub.
- Que peut faire un inconnu qui connaît l'adresse de votre API ? Il peut appeler le modèle autant de fois qu'il veut, sans identification : consommer les ressources du serveur (déni de service involontaire ou volontaire), extraire le comportement du modèle en l'interrogeant en boucle, et rien ne permet de savoir qui a fait quoi. Aucune trace d'identité, aucun moyen de couper un accès sans couper tout le monde.

## 2. Tester pour casser (bloc 2)

Activité 1 : cinq requêtes refusées (prévu / obtenu). ✏️ La colonne « Obtenu » est celle que vous relevez dans `/docs` ; ci-dessous les valeurs attendues avec la clé de test.

| Cas | Requête | Prévu | Obtenu |
|---|---|---|---|
| champ manquant | corps sans `poids_kg` | 422 | 422 |
| valeur absurde | `poids_kg: 99999` | 422 | 422 |
| texte au lieu d'un nombre | `distance_km: "beaucoup"` | 422 | 422 |
| champ en trop | `couleur: "rouge"` | 422 | 422 |
| mauvaise route | `POST /v1/predictt` | 404 | 404 |

Les 2 bugs volontaires (bornes de `logiai/api/schemas.py`) :

| Bug | Test qui l'a révélé | Comportement avant | Correction |
|---|---|---|---|
| 1 | `test_valeurs_limites[heure_depart-24-422]` | `heure_depart=24` acceptée (200) alors que l'heure va de 0 à 23 (la borne haute était `le=24`) | `le=23` |
| 2 | `test_valeurs_limites[nb_arrets--1-422]` | `nb_arrets=-1` acceptée (200) : aucune borne basse (`Field(le=15)` seul) | `ge=0, le=15` |

Pourquoi seuls les tests aux bornes les trouvent : les deux valeurs fautives sont impossibles mais « proches » d'une valeur valide ; une requête absurde comme `99999` est déjà refusée par la borne haute et ne révèle rien. Il faut tester les DEUX côtés de la borne de CHAQUE champ.

- Nombre de tests au départ / à la fin : ✏️ au départ : _relevé de votre premier `python -m pytest`_ ; à la fin : **58 tests, tous verts** (8 `test_api` + 5 `test_casser` + 32 `test_limites` + 11 `test_securite` + 2 `test_cors`).
- Deux tests que vous avez écrits et ce que chacun prouve :
  1. `test_valeurs_limites[heure_depart-24-422]` : prouve que l'heure 24 n'existe pas ; il a mis le bug 1 en évidence et empêche sa réapparition.
  2. `test_request_refuse[mauvaise route]` : prouve qu'une route inconnue donne 404, donc que l'API ne répond qu'aux routes du contrat.

## 3. Sécuriser (bloc 3)

| Requête | Code obtenu |
|---|---|
| `/v1/predict` sans clé | 401 |
| `/v1/predict` clé invalide | 401 |
| `/v1/predict` clé utilisateur | 200 |
| `/v1/model-info` clé utilisateur | 403 |
| `/v1/model-info` clé admin | 200 |

(✏️ `/v1/model-info` sans clé : 401. `/health` : 200 sans clé, public.)

Ma fonction `verify_api_key()` :

```python
def verify_api_key(x_api_key: str | None = Header(default=None)) -> str:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Clé API manquante : envoyez l'en-tête X-API-Key.",
                            headers={"WWW-Authenticate": "ApiKey"})
    if _egal(x_api_key, config.ADMIN_KEY):
        return "admin"
    if _egal(x_api_key, config.API_KEY):
        return "user"
    raise HTTPException(status_code=401, detail="Clé API invalide",
                        headers={"WWW-Authenticate": "ApiKey"})
```

- Pourquoi 401 dans un cas et 403 dans l'autre ? **401** = « je ne sais pas qui vous êtes » (clé absente ou fausse : authentification échouée). **403** = « je sais qui vous êtes (clé utilisateur valide), mais ce n'est pas permis » (autorisation refusée : `/v1/model-info` est réservé à l'admin).
- Ordre des contrôles : route (404) → clé (401/403) → données (422) → modèle (503). Une pluie de 500 mm sans clé donne donc 401 et non 422.
- Preuve que `.env` n'est pas dans Git (sortie de `git status`) : ✏️ coller votre sortie. Attendu : `.env` n'apparaît pas (il est dans `.gitignore`) ; seul `.env.example` (fausses valeurs) est versionné.

## 4. La page web (bloc 4)
- Message d'erreur affiché dans la console (F12) avant d'ajouter le CORS : ✏️ à recopier de votre console ; attendu : `Access to fetch at 'http://localhost:8000/v1/predict' from origin 'http://localhost:5500' has been blocked by CORS policy: Response to preflight request doesn't pass access control check: No 'Access-Control-Allow-Origin' header is present on the requested resource.`
- Ce que vous avez ajouté pour le corriger : `CORSMiddleware` dans `main.py`, avec `allow_origins=config.ALLOWED_ORIGINS`, `allow_methods=["GET","POST","OPTIONS"]`, `allow_headers=["Content-Type","X-API-Key"]` ; redémarrage d'uvicorn (la liste est lue au démarrage).
- Mon `fetch` (fonction `appelerApi`) :

```js
const reponse = await fetch(API_URL, {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-API-Key": cle },
  body: JSON.stringify(livraison),
});
const corps = await reponse.json();
return { status: reponse.status, corps };
```

- Vos 3 améliorations d'ergonomie :
  1. **422 lisible** : le `detail` (liste `{loc, msg}`) devient « champ : message » (ex. `distance_km : Input should be ...`).
  2. **Bouton désactivé pendant l'appel** (`bouton.disabled = true`, réactivé dans `finally`) : pas de double envoi.
  3. **Message clair si l'API est injoignable** : « API injoignable : le serveur est-il lancé sur le port 8000 ? … blocage CORS possible (F12) ».
- Ce qui s'affiche (✏️ à confirmer sur votre page) : livraison normale → « Probabilité de retard : xx % » (avec « Alerte » si ≥ seuil 0,4) ; pluie de 500 mm → message 422 lisible sur `pluie_mm` ; fausse clé → « Clé API absente ou invalide. ».
- Expérience CORS (page sur le port **5501**) : la page affiche « API injoignable… », et la console (F12) indique que la requête est bloquée par la politique CORS (origine `http://localhost:5501` absente de la liste). `curl.exe` fonctionne quand même parce que CORS est une règle appliquée **par le navigateur**, pas par l'API : curl n'est pas un navigateur et n'envoie aucune question de permission ; seule la clé compte. ✏️ joindre la capture de l'erreur du port 5501.

## 5. La clé visible dans le navigateur
- Où voyez-vous la clé dans F12 ? Onglet **Network** → requête `predict` → **Headers** → *Request Headers* → `X-API-Key: ...` (visible en clair pour celui qui utilise la page). ✏️ capture.
- Si elle était écrite dans le JavaScript de la page : tout visiteur ferait « Afficher le code source » ou F12 > Sources et la lirait, puis l'utiliserait avec curl ; la page étant publique, la clé le serait aussi.
- Deux façons d'éviter d'exposer une clé partagée dans une page web :
  1. **Faire saisir la clé par l'utilisateur** (une clé personnelle, révocable) comme dans notre page, au lieu de l'écrire dans le code.
  2. **Passer par un petit serveur intermédiaire (backend / proxy)** qui détient la clé côté serveur et appelle l'API ; la page n'appelle que ce serveur, éventuellement après connexion de l'utilisateur. (Variante : jetons temporaires à durée courte.)

## 6. Questions de compréhension
1. **Authentification vs autorisation ?** L'authentification établit *qui* appelle (la clé est-elle valide ? sinon 401). L'autorisation décide *ce qu'il a le droit de faire* (rôle `user` ou `admin` ; sinon 403).
2. **Pourquoi `compare_digest` plutôt que `==` ?** `==` s'arrête au premier caractère différent : le temps de réponse laisse deviner combien de caractères étaient justes (attaque par chronométrage). `compare_digest` prend un temps constant.
3. **Pourquoi le navigateur bloque-t-il la page (CORS) alors que `curl` fonctionne ?** CORS est une protection implémentée par le navigateur pour l'utilisateur (une page d'un autre site ne doit pas lire les réponses de l'API avec ses droits). curl, Java ou Python ne l'appliquent pas ; l'API, elle, se protège par la clé.
4. **Pourquoi la validation du navigateur ne remplace-t-elle pas celle de l'API ?** Le navigateur est chez le client, donc contournable (F12, curl, autre programme) : n'importe qui peut envoyer une pluie de 500 mm sans passer par la page. Seule la validation côté serveur est fiable.
5. **Que se passe-t-il si `LOGIAI_API_KEY` n'est pas définie, et pourquoi est-ce voulu ?** `config.API_KEY` vaut `None`, `_egal` renvoie `False` pour une clé non configurée, donc toute requête reçoit 401 (et `/health` indique `auth_configured: false`). C'est un **échec sûr** : en cas d'oubli de configuration, l'API se ferme au lieu de s'ouvrir à tous.

## 7. Lien de la pull request
✏️ https://github.com/<votre-compte>/<votre-depot>/pull/<numéro>  (relue et approuvée par : ............)
