# ADR 003 : sécurité de l'API LogiAI (transmission de la clé, origines CORS)

- **Statut :** accepté
- **Date :** 2026-11-11
- **Contexte :** l'API `/v1/predict` répondait 200 à n'importe qui. Elle doit être réservée aux programmes autorisés, et une page web servie sur `http://localhost:5500` doit pouvoir l'appeler (pas une page servie ailleurs).

## Décision 1 : la clé API voyage dans l'en-tête `X-API-Key`

**Choix :** en-tête HTTP `X-API-Key`. Secret lu dans `.env` au démarrage, jamais dans le code ni dans Git.

**Ce que les autres options feraient perdre :**
- **Clé dans l'URL** (`/v1/predict?cle=...`) : une URL est enregistrée partout (journaux du serveur, historique du navigateur, en-tête `Referer`, outils de supervision). La clé fuiterait dans des fichiers que personne ne protège comme un secret.
- **Clé dans le corps JSON :** elle se mélange aux données métier et au schéma `Livraison` (qui refuse les champs en trop), elle oblige à lire le corps avant d'authentifier (le contrôle « clé » doit passer AVANT « données »), et elle est impossible à utiliser sur un `GET` comme `/v1/model-info`. Un en-tête, lui, s'applique à toutes les routes de la même façon et reste à part des données.

**Conséquences :** deux rôles (`user`, `admin`), 401 si clé absente ou fausse, 403 si le rôle ne suffit pas. Comparaison avec `secrets.compare_digest` (temps constant). Clés non configurées : tout est refusé (échec sûr).

## Décision 2 : CORS avec une liste précise d'origines

**Choix :** `allow_origins = ["http://localhost:5500", "http://127.0.0.1:5500"]` (dans `config.ALLOWED_ORIGINS`), méthodes `GET, POST, OPTIONS`, en-têtes `Content-Type, X-API-Key`.

**Ce que l'autre option (`*`) ferait perdre :**
- N'importe quelle page de n'importe quel site pourrait faire lire les réponses de l'API par le navigateur d'un utilisateur : on perd le contrôle de qui a le droit d'appeler l'API depuis un navigateur.
- On perd la preuve que la liste fonctionne : avec `*`, la page du port 5501 ne serait plus bloquée et l'expérience CORS n'aurait plus de sens.
- Une liste explicite se relit et se relie à un besoin réel ; `*` est souvent laissé « temporairement » en production.

**Limite à retenir :** CORS est une règle du **navigateur**. `curl`, Java ou Python l'ignorent : ce n'est pas une protection de l'API. La clé reste indispensable, et le CORS protège seulement l'utilisateur contre une page qui utiliserait son navigateur.

## Conséquences communes
- Ajouter une origine = modifier `ALLOWED_ORIGINS` puis redémarrer uvicorn (liste lue au démarrage).
- La clé saisie dans la page est visible dans F12 > Network : la clé d'un utilisateur humain peut l'être, une clé partagée ne doit jamais être écrite dans le JavaScript.
