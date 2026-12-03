# Référence Complète de l'API REST — POLARIS

Toutes les routes sont préfixées par `/api`. Les erreurs suivent le format :
```json
{ "error": { "code": "CODE_ERREUR", "message": "Description lisible" } }
```

---

## 1. Santé
- **`GET /api/health`** (Public)  
  Réponse `200` : `{"status": "ok", "database": "ok"}` (ou `503` si la base est inaccessible).

---

## 2. Authentification (`/api/auth`)
- **`POST /api/auth/register`** (Public)  
  Corps : `{"username": "...", "email": "...", "password": "..."}` (`password` min 8 car.)  
  Réponse `201` : `{"user": {...}, "access_token": "..."}`  
  Erreurs : `400 VALIDATION_ERROR`, `409 CONFLICT` (email déjà utilisé).

- **`POST /api/auth/login`** (Public, limité à 10 tentatives / 60s par IP)  
  Corps : `{"email": "...", "password": "..."}`  
  Réponse `200` : `{"user": {...}, "access_token": "..."}`  
  Erreurs : `400 VALIDATION_ERROR`, `401 UNAUTHORIZED`, `429 RATE_LIMITED`.

- **`GET /api/auth/me`** (JWT requis)  
  Réponse `200` : `{"user": {...}}`  
  Erreurs : `401 UNAUTHORIZED` / `TOKEN_REVOKED` / `TOKEN_EXPIRED`.

- **`POST /api/auth/logout`** (JWT requis)  
  Réponse `200` : `{"message": "Successfully logged out."}` (révoque le `jti` en base).

---

## 3. Sondages (`/api/surveys`)
- **`GET /api/surveys`** (Public)  
  Paramètres query : `search` (ou `q`), `category`, `status` (`published`|`closed`), `sort` (`newest`|`popular`), `page`, `per_page`.  
  Réponse `200` : `{"surveys": [...], "pagination": {"page": 1, "per_page": 20, "total": N, "pages": P}}`.

- **`POST /api/surveys`** (JWT requis)  
  Corps : `{"title": "...", "description": "...", "category": "...", "visibility": "public|private", "is_anonymous": bool, "is_blind": bool, "one_response_per_user": bool, "start_date": ISO|null, "end_date": ISO|null, "is_demo": bool}`  
  Réponse `201` : `{"survey": {...}}`.

- **`GET /api/surveys/mine`** (JWT requis)  
  Réponse `200` : `{"surveys": [...], "pagination": {...}}`.

- **`GET /api/surveys/<id>`** (Public si public & non brouillon ; Créateur sinon)  
  Réponse `200` : `{"survey": {..., "questions": [...]}}`  
  Erreurs : `403 FORBIDDEN`, `404 NOT_FOUND`.

- **`PUT /api/surveys/<id>`** (Créateur uniquement)  
  Réponse `200` : `{"survey": {...}}`.

- **`DELETE /api/surveys/<id>`** (Créateur uniquement)  
  Réponse `200` : `{"message": "Survey deleted."}`.

- **`POST /api/surveys/<id>/publish`** (Créateur uniquement)  
  Vérifie qu'au moins une question valide existe, passe le statut à `published`, définit `published_at` et journalise `survey_published`.  
  Réponse `200` : `{"survey": {...}}`.

- **`POST /api/surveys/<id>/close`** (Créateur uniquement)  
  Passe le statut à `closed` et journalise `survey_closed`.  
  Réponse `200` : `{"survey": {...}}`.

---

## 4. Questions (`/api/surveys/<id>/questions`, `/api/questions/<id>`)
- **`POST /api/surveys/<id>/questions`** (Créateur uniquement)  
  Corps : `{"text": "...", "question_type": "bipolar|multiple_choice|yes_no|ranking|open_ended", "left_label": "...", "right_label": "...", "scale_min": 0, "scale_max": 100, "options": [...], "is_required": true}`  
  Réponse `201` : `{"question": {...}}`.

- **`PUT /api/questions/<id>`** (Créateur uniquement ; type verrouillé après publication)  
  Réponse `200` : `{"question": {...}}`.

- **`DELETE /api/questions/<id>`** (Créateur uniquement ; impossible de supprimer la dernière question d'un sondage publié)  
  Réponse `200` : `{"message": "Question deleted."}`.

- **`PUT /api/surveys/<id>/questions/reorder`** (Créateur uniquement)  
  Corps : `{"question_ids": [3, 1, 2]}`  
  Réponse `200` : `{"questions": [...]}`.

---

## 5. Participation & Votes
- **`POST /api/surveys/<id>/responses`** (JWT requis sauf si `is_anonymous = true`)  
  En-tête optionnel : `X-Participation-Token` (pour les sondages anonymes).  
  Corps : `{"answers": [{"question_id": 1, "numeric_value": 72, "explanation": "..."}]}` (ou `option_id`, `rankings`, `text_value` selon le type).  
  Réponse `201` : `{"response": {...}, "participation_token": "..."}` (le jeton est renvoyé uniquement pour un sondage anonyme).  
  Erreurs : `400 VALIDATION_ERROR`, `401 UNAUTHORIZED`, `403 FORBIDDEN`, `409 CONFLICT` (déjà participé).

- **`GET /api/surveys/<id>/participation-status`** (JWT ou `X-Participation-Token`)  
  Réponse `200` : `{"has_participated": true|false}`.

---

## 6. Analytique, Consensus, Bataille, Évolution & Passeport
*(Toutes les routes `/surveys/<id>/*` ci-dessous bloquent les non-créateurs avec `403 BLIND_RESULTS_HIDDEN` si `is_blind = true` et `status != "closed"`.)*

- **`GET /api/surveys/<id>/results`** : statistiques bipolaires, histogramme 10 classes, choix, classements, réponses libres + mots-clés, participation quotidienne.
- **`GET /api/surveys/<id>/consensus`** : score `[0, 100]`, classification (`high`|`moderate`|`low`), indicateur de polarisation (`sarle_bimodality_coefficient_and_cluster_split` si `n >= 30`).
- **`GET /api/surveys/<id>/battle?question_id=<qid>&page=1&per_page=20`** : comparaison Pôle A (`< midpoint`) vs Pôle B (`> midpoint`) avec explications anonymisées.
- **`POST /api/surveys/<id>/waves`** (Créateur uniquement) : crée une nouvelle vague brouillon en clonant les questions (`{"wave_label": "...", "start_date": ..., "end_date": ...}`).
- **`GET /api/surveys/<id>/evolution`** : comparaison chronologique des vagues compatibles et deltas consécutifs.
- **`GET /api/surveys/<id>/decision-passport`** : synthèse JSON ou PDF binaire avec `?format=pdf`.
- **`GET /api/stats/overview`** (JWT requis) : KPIs du créateur (`total_surveys`, `total_participants`, `total_votes`, `engagement_rate`, `votes_change_week_pct`, `votes_per_weekday`, `recent_activity`, `latest_survey_results`).
- **`GET /api/stats/public`** (Public) : compteurs réels séparés des données démo (`users`, `production`, `demo`).
