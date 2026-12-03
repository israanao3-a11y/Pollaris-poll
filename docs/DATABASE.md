# Schéma de Base de Données — POLARIS

La base de données est gérée via SQLAlchemy ORM avec 8 tables relationnelles.

```mermaid
erDiagram
    users ||--o{ surveys : "creator_id"
    users ||--o{ responses : "user_id"
    users ||--o{ activity_events : "user_id"
    surveys ||--o{ questions : "survey_id"
    surveys ||--o{ responses : "survey_id"
    surveys ||--o{ surveys : "parent_survey_id"
    surveys ||--o{ activity_events : "survey_id"
    questions ||--o{ options : "question_id"
    questions ||--o{ votes : "question_id"
    options ||--o{ votes : "option_id"
    responses ||--o{ votes : "response_id"
```

## Description des Tables

1. **`users`** : `id`, `username`, `email` (unique), `password_hash`, `created_at`.
2. **`token_blocklist`** : `id`, `jti` (unique, indexé), `expires_at`, `created_at` — stocke les JWT révoqués après `/api/auth/logout`.
3. **`surveys`** : `id`, `creator_id` (FK `users.id`), `title`, `description`, `category`, `cover_image_url`, `visibility` (`public`|`private`), `status` (`draft`|`published`|`closed`), `is_anonymous`, `is_blind`, `one_response_per_user`, `start_date`, `end_date`, `created_at`, `published_at`, `parent_survey_id` (auto-référence pour les vagues), `wave_label`, `is_demo`.
   - Contraintes : `end_date > start_date`, valeurs autorisées pour `visibility` et `status`.
4. **`questions`** : `id`, `survey_id` (FK `surveys.id`), `text`, `question_type` (`bipolar`|`multiple_choice`|`yes_no`|`ranking`|`open_ended`), `position`, `left_label`, `right_label`, `scale_min`, `scale_max`, `is_required`.
   - Contraintes : `scale_min < scale_max`, unicité `(survey_id, position)`.
5. **`options`** : `id`, `question_id` (FK `questions.id`), `text`, `position`.
6. **`responses`** : `id`, `survey_id` (FK `surveys.id`), `user_id` (nullable si anonyme), `participation_token_hash` (SHA-256, nullable), `submitted_at`.
   - Contraintes d'unicité partielle : `(survey_id, user_id)` si `user_id IS NOT NULL`, et `(survey_id, participation_token_hash)` si `participation_token_hash IS NOT NULL`.
7. **`votes`** : `id`, `response_id` (FK `responses.id`), `question_id` (FK `questions.id`), `option_id` (nullable), `numeric_value` (valeur bipolaire ou rang), `text_value` (texte libre), `explanation` (max 500 caractères).
   - Contraintes : unicité `(response_id, question_id, option_id)` et index unique partiel lorsque `option_id IS NULL`.
8. **`activity_events`** : `id`, `user_id` (FK `users.id`), `type` (`survey_published`|`survey_closed`|`response_received`|`decision_passport_generated`), `survey_id` (FK `surveys.id`), `created_at`.
