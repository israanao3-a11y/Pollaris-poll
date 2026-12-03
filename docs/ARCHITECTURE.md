# Architecture Technique — POLARIS

## 1. Vue d'ensemble
POLARIS suit une architecture **client-serveur découplée** :
- **Frontend SPA** (`frontend/`) : React 18 + Vite 5, communiquant exclusivement via JSON/HTTP avec `/api/*`. En développement, Vite proxie `/api` vers `http://127.0.0.1:5000`.
- **Backend REST** (`backend/`) : Flask 3 structuré en couches (*Routes → Services → Modèles ORM*).

```mermaid
flowchart TB
    subgraph Client ["Frontend (React + Vite)"]
        UI[Pages & Composants UI]
        CTX[AuthContext & ToastContext]
        AX[Axios Client + Intercepteur JWT]
    end

    subgraph Server ["Backend (Flask)"]
        RT[Blueprints Routes]
        RL[Rate Limiter & Marshmallow]
        SV[Services Métier & Analytique]
        MD[Modèles SQLAlchemy]
        PDF[ReportLab + Matplotlib]
    end

    UI --> CTX
    UI --> AX
    AX -->|HTTP /api/*| RT
    RT --> RL
    RL --> SV
    SV --> MD
    SV --> PDF
    MD --> DB[(SQLite / PostgreSQL)]
```

## 2. Séparation des Responsabilités
1. **Couche Routes (`backend/app/routes/`)** : extraction des paramètres HTTP, vérification JWT (`@jwt_required`), validation des entrées via Marshmallow, appel au service, sérialisation JSON. Aucune logique métier lourde ni requête SQL directe.
2. **Couche Services (`backend/app/services/`)** : règles métier (verrouillage des questions publiées, contrôle créateur, calculs statistiques, génération PDF).
3. **Couche Modèles (`backend/app/models/`)** : définition des tables, clés étrangères, index, contraintes `CHECK` et `UNIQUE` au niveau SGBD.
4. **Couche Utilitaires (`backend/app/utils/`)** : enveloppe d'erreur JSON homogène (`errors.py`), schémas de validation (`schemas.py`), limitation de débit (`rate_limit.py`), gestion UTC (`time.py`).

## 3. Sécurité & Gestion d'Erreurs
- **Authentification** : JWT Bearer dans l'en-tête `Authorization`, révocation immédiate à la déconnexion via `TokenBlocklist`.
- **Protection anti-brute-force** : `SlidingWindowRateLimiter` sur `POST /api/auth/login` (10 requêtes / 60s par IP, réponse `429 RATE_LIMITED`).
- **Enveloppe d'erreur unique** : `{"error": {"code": "...", "message": "..."}}` sans aucune trace d'exécution (*stack trace*) exposée en production.
