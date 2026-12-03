# Explication du Backend pour la Soutenance — POLARIS

Ce document explique l'architecture et le fonctionnement interne du backend Flask afin de préparer une présentation orale et de répondre aux questions du jury.

---

## 1. Visite Guidée Fichier par Fichier

### Racine & Application Factory
- **`run.py`** : Point d'entrée. Appelle `create_app()`, crée les tables (`db.create_all()`) puis lance le serveur Flask sur le port `5000`.
- **`backend/app/__init__.py`** : *Application Factory* `create_app(config_name)`. Charge `.env`, applique la configuration (`development`, `testing`, `production`), initialise `db`, `jwt`, `cors`, enregistre les gestionnaires d'erreurs JSON, le callback de liste noire JWT (`is_token_revoked`) et les 6 blueprints.
- **`backend/app/config.py`** : Centralise toutes les constantes métier (longueurs max, seuils de consensus `75.0` et `50.0`, seuil de polarisation `n >= 30`, coefficient de Sarle `0.555`, libellés `Lun..Dim`) et les classes de configuration.
- **`backend/app/extensions.py`** : Instancie `db = SQLAlchemy()`, `jwt = JWTManager()`, `cors = CORS()` sans les lier immédiatement à une app (évite les imports circulaires).

### Modèles (`backend/app/models/`)
- **`user.py`** : Utilisateur (`username`, `email` unique, `password_hash`). `to_dict()` exclut systématiquement `password_hash`.
- **`token_blocklist.py`** : Stocke les `jti` révoqués lors du `/api/auth/logout`.
- **`survey.py`** : Sondage avec statut (`draft`, `published`, `closed`), visibilité (`public`, `private`), drapeaux (`is_anonymous`, `is_blind`, `one_response_per_user`, `is_demo`), dates (`published_at`, `start_date`, `end_date`) et lien `parent_survey_id` pour les vagues.
- **`question.py`** & **`option.py`** : Questions typées (`bipolar`, `multiple_choice`, `yes_no`, `ranking`, `open_ended`) et options ordonnées.
- **`response.py`** & **`vote.py`** : Une `Response` représente la soumission d'un participant ; elle contient un `Vote` par question (ou par option classée en `ranking`).
- **`activity_event.py`** : Journal d'événements pour le tableau de bord créateur (`survey_published`, `survey_closed`, `response_received`, `decision_passport_generated`).

### Routes, Services & Utilitaires
- **`routes/`** : `health.py`, `auth.py`, `surveys.py`, `questions.py`, `responses.py`, `analytics.py`.
- **`services/`** : Toute la logique métier et les calculs statistiques (`auth_service.py`, `survey_service.py`, `question_service.py`, `voting_service.py`, `analytics_service.py`, `consensus_service.py`, `battle_service.py`, `evolution_service.py`, `passport_service.py`, `stats_service.py`).
- **`utils/`** : `errors.py` (exceptions `APIError` -> JSON), `schemas.py` (validation Marshmallow et blocage du mass-assignment), `validators.py` (`get_json_body`), `rate_limit.py` (anti-brute-force sur `/login`), `time.py` (`utcnow`, `ensure_utc`).

---

## 2. Cycle de Vie d'une Requête HTTP

1. **Réception** : Flask route la requête vers le Blueprint correspondant (ex. `POST /api/surveys/1/responses`).
2. **Sécurité & Auth** : `@jwt_required()` vérifie la signature du JWT et consulte `TokenBlocklist` via `check_if_token_revoked`. Pour `/login`, `login_rate_limiter.check(ip)` vérifie le quota.
3. **Validation** : `get_json_body()` vérifie que le corps est un objet JSON valide ; le schéma Marshmallow valide les types, bornes et rejette tout champ inconnu.
4. **Logique Métier** : La route délègue au service Python pur qui interagit avec SQLAlchemy.
5. **Réponse ou Erreur** : Le résultat est sérialisé en JSON (`jsonify`). En cas d'exception `APIError` (ou `ValidationError`, `IntegrityError`, `Exception`), `errors.py` renvoie une réponse JSON uniforme sans *stack trace*.

---

## 3. Exemple Détaillé : Parcours d'un Vote Bipolaire (HTTP → Base → Graphique)

1. **Requête HTTP** : Le frontend envoie `POST /api/surveys/1/responses` avec `{"answers": [{"question_id": 1, "numeric_value": 72, "explanation": "Hybride efficace"}]}`.
2. **Route (`responses.py`)** : `post_survey_response(1)` lit `X-Participation-Token` (s'il existe) et appelle `voting_service.submit_response(...)`.
3. **Service (`voting_service.py`)** :
   - Vérifie que le sondage est `published` et dans sa fenêtre de dates (`start_date`/`end_date`).
   - Si anonyme sans jeton, génère `secrets.token_urlsafe(32)` et calcule son hash SHA-256 (`participation_token_hash`).
   - Vérifie l'unicité (par `user_id` ou `participation_token_hash`) si `one_response_per_user = True`.
   - Valide que `72` est bien dans `[scale_min, scale_max]` (`[0, 100]`).
   - Crée une ligne `Response`, une ligne `Vote(question_id=1, numeric_value=72.0, explanation="Hybride efficace")` et une ligne `ActivityEvent(type="response_received")`, puis `db.session.commit()`.
   - Renvoie `201 Created` avec le `participation_token` en clair (stocké côté client dans `localStorage`).
4. **Lecture vers Graphique (`GET /api/surveys/1/results`)** :
   - `analytics_service.get_survey_results(1)` charge les `Vote` liés au sondage, normalise les valeurs, calcule `mean`, `median`, `std_dev`, répartit `72` dans la classe `70–80` de l'histogramme (`build_histogram`), puis renvoie le JSON consommé directement par Recharts dans `ResultsPage.jsx`.

---

## 4. 15 Questions Probables du Jury & Réponses

1. **Pourquoi Flask plutôt que Django ?**  
   Flask offre une architecture modulaire explicite (*Application Factory*, Blueprints, Services séparés) sans imposer d'admin ou de conventions monolithiques, idéale pour une API REST découplée.
2. **Comment évitez-vous les injections SQL ?**  
   Toutes les requêtes passent par SQLAlchemy ORM avec paramètres liés ; aucune concaténation de chaînes SQL n'est utilisée.
3. **Comment fonctionne l'anonymat des votes ?**  
   Dans un sondage anonyme, `Response.user_id` reste `NULL`. Un jeton aléatoire de 32 octets est généré, seul son hash SHA-256 est stocké en base, et le jeton brut est retourné au client pour empêcher un double vote sans identifier l'utilisateur.
4. **Comment garantissez-vous qu'un utilisateur ne voit pas les résultats d'un sondage aveugle ?**  
   `get_survey_for_analytics()` vérifie `survey.is_blind and survey.status != "closed" and not is_creator` et lève `403 BLIND_RESULTS_HIDDEN` sur `/results`, `/consensus`, `/battle` et `/decision-passport` (JSON et PDF).
5. **Comment révoquer un JWT alors que JWT est stateless ?**  
   Chaque token possède un identifiant unique `jti`. Lors de `POST /api/auth/logout`, ce `jti` est enregistré dans la table `token_blocklist`, vérifiée à chaque requête protégée.
6. **Comment empêchez-vous la modification des questions après publication ?**  
   `question_service.update_question()` verrouille le `question_type` une fois le sondage publié et `delete_question()` interdit de supprimer la dernière question d'un sondage publié.
7. **Pourquoi normaliser les valeurs bipolaires sur `[0, 1]` avant de calculer le consensus ?**  
   Pour que le score de consensus (`0` à `100`) soit indépendant de l'échelle choisie par le créateur (ex. `0..100`, `-50..50` ou `1..10`).
8. **Pourquoi utiliser l'écart-type de population (`pstdev`) plutôt que d'échantillon (`stdev`) ?**  
   Le score mesure la dispersion exacte des réponses observées dans le sondage ; de plus, sur `[0, 1]`, le maximum théorique de `pstdev` est exactement `0.5` (cas 50% à 0 et 50% à 1), ce qui donne la borne exacte `0` dans `100 * (1 - 2 * pstdev)`.
9. **Pourquoi exiger `n >= 30` pour l'indicateur de polarisation ?**  
   Le coefficient de bimodalité de Sarle utilise l'asymétrie et l'aplatissement (moments d'ordre 3 et 4), qui sont très instables sur de petits échantillons.
10. **Comment gérez-vous le mass-assignment ?**  
    Marshmallow rejette par défaut tout champ non déclaré dans le schéma (`400 VALIDATION_ERROR`), empêchant l'injection de `creator_id` ou `status`.
11. **Comment le PDF est-il généré sans navigateur headless ?**  
    Matplotlib (backend `Agg` sans affichage) génère les histogrammes en mémoire (`BytesIO`), puis ReportLab assemble le document PDF avec tableaux et observations.
12. **Comment l'évolution entre vagues gère-t-elle des questions modifiées ?**  
    `evolution_service.py` apparie les questions compatibles entre vagues (même position, type, texte et bornes) et liste explicitement les questions exclues dans `excluded`.
13. **Comment protégez-vous `/api/auth/login` contre le brute-force ?**  
    Un `SlidingWindowRateLimiter` en mémoire limite chaque IP à 10 tentatives par fenêtre de 60 secondes (`429 RATE_LIMITED` + en-tête `Retry-After`).
14. **Comment les mots-clés des réponses libres sont-ils extraits ?**  
    Tokenisation par expression régulière, filtrage des mots de moins de 3 caractères et exclusion d'une liste de mots vides (*stopwords*) français et anglais (`STOPWORDS_EN_FR`).
15. **Quelle est la différence entre `development`, `testing` et `production` ?**  
    `testing` utilise SQLite `:memory:` avec `TESTING=True` ; `development` active `DEBUG=True` et SQLite local ; `production` désactive `DEBUG` et exige des origines `CORS_ORIGINS` explicites.
