# Guide de Tests & Qualité — POLARIS

## 1. Suite de Tests Backend (Pytest)
Les tests utilisent une base SQLite isolée en mémoire (`TestingConfig`) et réinitialisent le limiteur de débit avant chaque test.

```powershell
.venv\Scripts\python.exe -m pytest -v
```

### Couverture Actuelle (45 tests)
- `test_foundation.py` : santé `/api/health`, enveloppe d'erreur JSON.
- `test_models.py` : contraintes `CHECK` et `UNIQUE` des modèles SQLAlchemy.
- `test_auth.py` : inscription, connexion, `/me`, révocation JWT au logout.
- `test_surveys_questions.py` : CRUD sondages/questions, publication, clôture, verrouillage après publication.
- `test_voting.py` : votes bipolaires, QCM, Oui/Non, classement, libre, jetons anonymes, anti-doublon.
- `test_analytics.py` : histogrammes, mots-clés FR/EN, participation quotidienne, blocage aveugle.
- `test_consensus.py` : score de consensus, seuils `high`/`moderate`/`low`, indicateur de polarisation (`n >= 30`).
- `test_battle.py` : pôles A/B, pagination des explications, cas d'égalité.
- `test_evolution.py` : création de vagues, appariement des questions, deltas.
- `test_passport.py` : Passeport JSON et rendu binaire PDF (`%PDF-`).
- `test_stats.py` & `test_phase0_additions.py` : `published_at`, `ActivityEvent`, `/stats/overview`, `/stats/public`.
- `test_seed.py` : idempotence de `backend/seed.py` et préservation des données non-démo avec `--reset`.
- `test_security_audit.py` : rate limiting sur `/login` (`429`), révocation JWT, autorisation inter-utilisateurs, rejet du mass-assignment, étanchéité des sondages aveugles/privés.

## 2. Suite de Tests Frontend (Vitest + React Testing Library)
```powershell
cd frontend
npm test -- --run
```

### Couverture Actuelle (5 fichiers, 11 tests)
- `AuthAndRouting.test.jsx` : redirection des routes protégées, page d'accueil, validation des formulaires de connexion et d'inscription.
- `BipolarSpectrum.test.jsx` : rendu des bornes et du point médian, navigation clavier (flèches, `Home`, `End`), mode lecture seule.
- `CreateWizard.test.jsx` : validation d'étape et création brouillon + question bipolaire.
- `VotePage.test.jsx` : parcours complet de vote anonyme et stockage du jeton.
- `ResultsPage.test.jsx` : graphiques, classification du consensus et gestion de l'erreur `403 BLIND_RESULTS_HIDDEN`.

## 3. Build de Production Frontend
```powershell
cd frontend
npm run build
```
Vérifie le bundling Vite sans erreur dans `frontend/dist/`.
