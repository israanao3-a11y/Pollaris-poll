# POLARIS — Plateforme d'Analyse d'Opinions & Sondages Bipolaires

> **Beyond Opinions. Discover Perspectives.**  
> *Une plateforme intelligente pour sonder, analyser et comprendre les opinions.*

---

## 1. Présentation & Problématique

Les outils de sondage classiques (QCM, Oui/Non) réduisent souvent des débats nuancés à des choix binaires, masquant l'intensité des convictions, la dispersion réelle et les dynamiques de polarisation.

**POLARIS** répond à cette limite en combinant :
- un **spectre bipolaire continu** (`[scale_min, scale_max]`, par défaut `0` à `100`) avec explication textuelle optionnelle ;
- des **indicateurs statistiques rigoureux** calculés côté serveur (moyenne, médiane, écart-type, histogramme à 10 classes, score de consensus, coefficient de bimodalité de Sarle) ;
- une **Bataille d'opinions** opposant les arguments des deux pôles ;
- un suivi longitudinal par **vagues datées** (*Opinion Evolution*) ;
- un **Passeport de décision** exportable en JSON et en **PDF** (ReportLab + Matplotlib).

### Objectifs & Aspects Innovants
1. **Mesure continue de l'opinion** : capturer la nuance et la force d'adhésion plutôt qu'un simple vote binaire.
2. **Détection objective du consensus et de la polarisation** : distinguer un vrai consensus, une dispersion uniforme et une polarisation bimodale (deux camps opposés).
3. **Intégrité et anonymat** : mode aveugle (*blind*) masquant les résultats jusqu'à la clôture, et mode anonyme avec jeton aléatoire haché en SHA-256 (`X-Participation-Token`).
4. **Traçabilité décisionnelle** : génération d'un Passeport de décision PDF prêt pour le partage.

---

## 2. Stack Technique & Justification

| Couche | Technologie | Justification |
| :--- | :--- | :--- |
| **Backend** | Python 3.12, Flask 3, SQLAlchemy, Marshmallow | Architecture modulaire légère, ORM robuste (anti-injection SQL), validation stricte des schémas |
| **Authentification** | Flask-JWT-Extended + Werkzeug (`pbkdf2:sha256` / `scrypt`) | Tokens JWT stateless avec révocation explicite via `TokenBlocklist` |
| **Analytique & PDF** | `statistics`, ReportLab, Matplotlib (`Agg`) | Calculs déterministes en Python pur et génération PDF serveur sans dépendance navigateur |
| **Base de données** | SQLite (dev/test) / PostgreSQL (prod via `DATABASE_URL`) | Zéro configuration en développement et en tests (`:memory:`), compatible PostgreSQL en production |
| **Frontend** | React 18, Vite 5, Tailwind CSS v4, React Router v6 | Interface réactive, build rapide, thème sombre Midnight/Violet fidèle à la maquette |
| **Visualisation & API** | Recharts, Axios, Lucide React | Graphiques interactifs responsives, intercepteurs JWT et gestion centralisée des erreurs 401 |
| **Tests** | Pytest (45 tests) + Vitest / React Testing Library (11 tests) | Couverture unitaire, sécurité, API et parcours critiques |

---

## 3. Architecture Globale

```mermaid
flowchart LR
    U[Navigateur Utilisateur] -->|HTTP / Vite Proxy :5173| FE[Frontend React + Vite]
    FE -->|REST JSON + JWT / X-Participation-Token| API[Flask API :5000]
    API --> MW[Rate Limiter & Marshmallow Schemas]
    MW --> SVC[Services Métier & Analytique]
    SVC --> ORM[SQLAlchemy ORM]
    ORM --> DB[(SQLite / PostgreSQL)]
    SVC --> PDF[ReportLab + Matplotlib Agg]
```

Voir [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) pour les détails complets.

---

## 4. Schéma de Base de Données

```mermaid
erDiagram
    USERS ||--o{ SURVEYS : "crée"
    USERS ||--o{ RESPONSES : "soumet (si non anonyme)"
    USERS ||--o{ ACTIVITY_EVENTS : "reçoit"
    SURVEYS ||--o{ QUESTIONS : "contient"
    SURVEYS ||--o{ RESPONSES : "reçoit"
    SURVEYS ||--o{ SURVEYS : "parent_survey_id (vagues)"
    SURVEYS ||--o{ ACTIVITY_EVENTS : "concerne"
    QUESTIONS ||--o{ OPTIONS : "propose"
    QUESTIONS ||--o{ VOTES : "reçoit"
    OPTIONS ||--o{ VOTES : "sélectionnée"
    RESPONSES ||--o{ VOTES : "regroupe"
```

Voir [docs/DATABASE.md](docs/DATABASE.md) pour la description complète des 8 tables et contraintes.

---

## 5. Modules Backend (`backend/app/`)

- **`__init__.py`** : *Application Factory* (`create_app`), initialisation des extensions (`db`, `jwt`, `cors`), enregistrement des blueprints et du vérificateur de révocation JWT.
- **`config.py`** : Constantes métier (seuils de consensus, bornes d'échelle, limites de longueur) et configurations (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`).
- **`extensions.py`** : Instances partagées `SQLAlchemy`, `JWTManager`, `CORS`.
- **`models/`** : `User`, `TokenBlocklist`, `Survey`, `Question`, `Option`, `Response`, `Vote`, `ActivityEvent`.
- **`routes/`** : Blueprints REST (`health.py`, `auth.py`, `surveys.py`, `questions.py`, `responses.py`, `analytics.py`).
- **`services/`** :
  - `auth_service.py` : inscription, connexion, révocation JWT.
  - `survey_service.py` : CRUD sondages, publication, clôture, filtrage/pagination.
  - `question_service.py` : CRUD questions, réordonnancement, verrouillage après publication.
  - `voting_service.py` : validation et enregistrement atomique des votes, gestion des jetons anonymes.
  - `analytics_service.py` : agrégation des résultats, histogrammes, mots-clés FR/EN, participation quotidienne.
  - `consensus_service.py` : score de consensus `[0, 100]` et indicateur de polarisation bimodale.
  - `battle_service.py` : comparaison Pôle A vs Pôle B et explications paginées.
  - `evolution_service.py` : clonage de vagues et comparaison longitudinale.
  - `passport_service.py` : synthèse JSON et rendu PDF du Passeport de décision.
  - `stats_service.py` : statistiques créateur (`/stats/overview`) et publiques (`/stats/public`).
- **`utils/`** : `errors.py`, `schemas.py`, `validators.py`, `time.py`, `rate_limit.py`.
- **`seed.py`** : Script idempotent de génération de données de démonstration (`is_demo = True`).

---

## 6. Endpoints REST (Résumé)

| Méthode | Endpoint | Auth | Rôle |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | État de santé API + base |
| `POST` | `/api/auth/register` | Public | Inscription + JWT |
| `POST` | `/api/auth/login` | Public (limité 10/min) | Connexion + JWT |
| `GET` | `/api/auth/me` | JWT | Profil courant |
| `POST` | `/api/auth/logout` | JWT | Révocation du JWT |
| `GET` | `/api/surveys` | Public | Explorer les sondages publics |
| `POST` | `/api/surveys` | JWT | Créer un sondage brouillon |
| `GET` | `/api/surveys/mine` | JWT | Lister ses propres sondages |
| `GET/PUT/DELETE` | `/api/surveys/<id>` | Public/Créateur | Lire, modifier, supprimer |
| `POST` | `/api/surveys/<id>/publish` | Créateur | Publier un sondage |
| `POST` | `/api/surveys/<id>/close` | Créateur | Clôturer un sondage |
| `POST` | `/api/surveys/<id>/questions` | Créateur | Ajouter une question |
| `PUT/DELETE` | `/api/questions/<id>` | Créateur | Modifier/supprimer une question |
| `PUT` | `/api/surveys/<id>/questions/reorder` | Créateur | Réordonner les questions |
| `POST` | `/api/surveys/<id>/responses` | JWT ou Anonyme | Soumettre une réponse |
| `GET` | `/api/surveys/<id>/participation-status` | JWT ou Token | Vérifier si déjà voté |
| `GET` | `/api/surveys/<id>/results` | Public/Créateur* | Résultats agrégés |
| `GET` | `/api/surveys/<id>/consensus` | Public/Créateur* | Consensus & polarisation |
| `GET` | `/api/surveys/<id>/battle` | Public/Créateur* | Bataille d'opinions |
| `POST` | `/api/surveys/<id>/waves` | Créateur | Créer une nouvelle vague |
| `GET` | `/api/surveys/<id>/evolution` | Public/Créateur* | Évolution entre vagues |
| `GET` | `/api/surveys/<id>/decision-passport` | Public/Créateur* | Passeport JSON ou `?format=pdf` |
| `GET` | `/api/stats/overview` | JWT | KPIs et activité du créateur |
| `GET` | `/api/stats/public` | Public | Compteurs publics (prod vs démo) |

*\*Bloqué (`403 BLIND_RESULTS_HIDDEN`) pour les non-créateurs tant qu'un sondage aveugle n'est pas clôturé.*  
Documentation détaillée dans [docs/API.md](docs/API.md).

---

## 7. Calcul Bipolaire & Algorithme de Consensus

1. **Normalisation** sur `[0, 1]` : `u_i = (v_i - scale_min) / (scale_max - scale_min)`.
2. **Score de consensus** (`0` à `100`) : `score = clamp(100 * (1 - 2 * pstdev(u)), 0, 100)`.
   - `>= 75` : **Bon consensus** (`high`)
   - `50 .. 74.99` : **Consensus modéré** (`moderate`)
   - `< 50` : **Faible consensus** (`low`)
3. **Indicateur de polarisation** (activé si `n >= 30`) : combine le coefficient de bimodalité de Sarle (`BC > 0.555`) et la répartition en deux pôles (`left >= 25%`, `right >= 25%`, `center <= 30%`).

Voir les exemples numériques complets dans [docs/CONSENSUS_FORMULA.md](docs/CONSENSUS_FORMULA.md).

---

## 8. Installation, Démarrage & Tests

### Prérequis
- Python 3.12+
- Node.js 20+ et npm

### Installation
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm install
```

### Initialisation & Données de démonstration
```powershell
# Initialiser et peupler les données de démo (idempotent)
.venv\Scripts\python.exe -m backend.seed

# Réinitialiser uniquement les données is_demo = true puis re-peupler
.venv\Scripts\python.exe -m backend.seed --reset
```
Comptes de démonstration créés :
- `claire.dubois@polaris.demo` — mot de passe : `DemoPassword123!`
- `thomas.bernard@polaris.demo` — mot de passe : `DemoPassword123!`

### Démarrage (2 terminaux)
```powershell
# Terminal 1 : Backend Flask (port 5000)
.venv\Scripts\python.exe run.py

# Terminal 2 : Frontend Vite (port 5173 avec proxy /api -> :5000)
cd frontend
npm run dev
```

### Exécution des Tests
```powershell
# Backend (45 tests Pytest)
.venv\Scripts\python.exe -m pytest -v

# Frontend (11 tests Vitest + Build production)
cd frontend
npm test -- --run
npm run build
```

### Scénarios de Démonstration
1. **Explorer les distributions** : se connecter avec `claire.dubois@polaris.demo`, ouvrir *Explorer* puis consulter les résultats des sondages *Télétravail hybride* (bon consensus), *Semaine de 4 jours* (modéré) et *IA générative en entreprise* (polarisé bimodal + *Bataille d'opinions*).
2. **Sondage aveugle & anonyme** : tester *Évaluation de la réforme interne* (résultats masqués aux non-créateurs tant qu'il est ouvert) et *Qualité de vie au travail* (vote sans compte via jeton anonyme).
3. **Évolution d'opinion** : ouvrir *Baromètre Confiance Numérique — Vague 1*, onglet *Évolution* pour visualiser la progression sur 3 vagues datées.
4. **Passeport de décision PDF** : cliquer sur *Télécharger le rapport PDF* depuis les résultats ou la page Passeport.
