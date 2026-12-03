"""Idempotent demo data seeder for Polaris.

Usage:
    python -m backend.seed
    python -m backend.seed --reset
"""

import argparse
from datetime import timedelta
import hashlib
import os
import random

from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.app.config import (
    ACTIVITY_PASSPORT_GENERATED,
    ACTIVITY_RESPONSE_RECEIVED,
    ACTIVITY_SURVEY_PUBLISHED,
    YES_NO_OPTION_NO,
    YES_NO_OPTION_YES,
)
from backend.app.extensions import db
from backend.app.models.activity_event import ActivityEvent
from backend.app.models.option import Option
from backend.app.models.question import Question
from backend.app.models.response import Response
from backend.app.models.survey import Survey
from backend.app.models.user import User
from backend.app.models.vote import Vote
from backend.app.utils.time import utcnow

DEMO_USERS = [
    {
        "username": "Claire Dubois",
        "email": "claire.dubois@polaris.demo",
        "password": "DemoPassword123!",
    },
    {
        "username": "Thomas Bernard",
        "email": "thomas.bernard@polaris.demo",
        "password": "DemoPassword123!",
    },
]

DEMO_MARKER_TITLE = "Sondage Bipolaire — Télétravail hybride"


def _token_hash(seed_key: str) -> str:
    return hashlib.sha256(seed_key.encode("utf-8")).hexdigest()


def _get_or_create_demo_users() -> list[User]:
    users = []
    for spec in DEMO_USERS:
        user = User.query.filter_by(email=spec["email"]).first()
        if user is None:
            user = User(
                username=spec["username"],
                email=spec["email"],
                password_hash=generate_password_hash(spec["password"]),
            )
            db.session.add(user)
            db.session.flush()
        users.append(user)
    return users


def reset_demo_data() -> int:
    """Delete ONLY surveys marked with is_demo=True and their dependent records."""
    demo_surveys = Survey.query.filter_by(is_demo=True).all()
    if not demo_surveys:
        return 0

    demo_ids = [s.id for s in demo_surveys]

    # Clear self-referential wave links first to avoid FK issues
    Survey.query.filter(Survey.id.in_(demo_ids)).update(
        {Survey.parent_survey_id: None}, synchronize_session=False
    )
    ActivityEvent.query.filter(ActivityEvent.survey_id.in_(demo_ids)).delete(
        synchronize_session=False
    )

    resp_ids = [
        r.id
        for r in Response.query.filter(Response.survey_id.in_(demo_ids))
        .with_entities(Response.id)
        .all()
    ]
    if resp_ids:
        Vote.query.filter(Vote.response_id.in_(resp_ids)).delete(
            synchronize_session=False
        )
        Response.query.filter(Response.id.in_(resp_ids)).delete(
            synchronize_session=False
        )

    q_ids = [
        q.id
        for q in Question.query.filter(Question.survey_id.in_(demo_ids))
        .with_entities(Question.id)
        .all()
    ]
    if q_ids:
        Option.query.filter(Option.question_id.in_(q_ids)).delete(
            synchronize_session=False
        )
        Question.query.filter(Question.id.in_(q_ids)).delete(
            synchronize_session=False
        )

    deleted = Survey.query.filter(Survey.id.in_(demo_ids)).delete(
        synchronize_session=False
    )
    db.session.commit()
    return deleted


def _add_survey_with_question(
    creator: User,
    *,
    title: str,
    description: str,
    category: str,
    question_text: str,
    question_type: str,
    left_label: str | None = None,
    right_label: str | None = None,
    options: list[str] | None = None,
    is_anonymous: bool = False,
    is_blind: bool = False,
    parent_survey_id: int | None = None,
    wave_label: str | None = None,
    published_days_ago: int = 10,
) -> tuple[Survey, Question, list[Option]]:
    now = utcnow()
    pub_dt = now - timedelta(days=published_days_ago)
    survey = Survey(
        creator_id=creator.id,
        title=title,
        description=description,
        category=category,
        visibility="public",
        status="published",
        is_anonymous=is_anonymous,
        is_blind=is_blind,
        one_response_per_user=True,
        created_at=pub_dt - timedelta(hours=2),
        published_at=pub_dt,
        parent_survey_id=parent_survey_id,
        wave_label=wave_label,
        is_demo=True,
    )
    db.session.add(survey)
    db.session.flush()

    question = Question(
        survey_id=survey.id,
        text=question_text,
        question_type=question_type,
        position=1,
        left_label=left_label,
        right_label=right_label,
        scale_min=0 if question_type == "bipolar" else None,
        scale_max=100 if question_type == "bipolar" else None,
        is_required=True,
    )
    db.session.add(question)
    db.session.flush()

    created_options = []
    if question_type == "yes_no":
        options = [YES_NO_OPTION_YES, YES_NO_OPTION_NO]
    if options:
        for idx, opt_text in enumerate(options, start=1):
            opt = Option(question_id=question.id, text=opt_text, position=idx)
            db.session.add(opt)
            created_options.append(opt)
        db.session.flush()

    db.session.add(
        ActivityEvent(
            user_id=creator.id,
            type=ACTIVITY_SURVEY_PUBLISHED,
            survey_id=survey.id,
            created_at=pub_dt,
        )
    )
    return survey, question, created_options


def _add_bipolar_responses(
    survey: Survey,
    question: Question,
    creator: User,
    values: list[float],
    explanations: list[str | None],
    rng: random.Random,
    max_days_ago: int = 12,
    log_recent_events: bool = True,
):
    now = utcnow()
    for idx, val in enumerate(values):
        days_ago = rng.randint(0, max_days_ago)
        hours_ago = rng.randint(0, 23)
        submitted_at = now - timedelta(days=days_ago, hours=hours_ago)
        tok = _token_hash(f"demo-{survey.id}-{idx}")
        resp = Response(
            survey_id=survey.id,
            user_id=None,
            participation_token_hash=tok,
            submitted_at=submitted_at,
        )
        db.session.add(resp)
        db.session.flush()

        db.session.add(
            Vote(
                response_id=resp.id,
                question_id=question.id,
                numeric_value=round(max(0.0, min(100.0, float(val))), 1),
                explanation=explanations[idx] if idx < len(explanations) else None,
            )
        )
        if log_recent_events and idx < 4:
            db.session.add(
                ActivityEvent(
                    user_id=creator.id,
                    type=ACTIVITY_RESPONSE_RECEIVED,
                    survey_id=survey.id,
                    created_at=submitted_at,
                )
            )


def seed_demo_data(reset: bool = False) -> dict:
    """Seed idempotent demo surveys and responses with a fixed random seed."""
    if reset:
        reset_demo_data()

    existing = Survey.query.filter_by(is_demo=True, title=DEMO_MARKER_TITLE).first()
    if existing is not None:
        return {"skipped": True, "demo_surveys": Survey.query.filter_by(is_demo=True).count()}

    rng = random.Random(42)
    claire, thomas = _get_or_create_demo_users()

    # 1. Bipolar - High consensus (45 responses around 78)
    s_high, q_high, _ = _add_survey_with_question(
        claire,
        title=DEMO_MARKER_TITLE,
        description="Mesure du consensus autour d'une organisation hybride à 2-3 jours de télétravail.",
        category="Travail",
        question_text="Quelle place doit occuper le télétravail dans la semaine type ?",
        question_type="bipolar",
        left_label="100% présentiel",
        right_label="Télétravail majoritaire",
        published_days_ago=14,
    )
    high_vals = [max(0, min(100, rng.gauss(78, 7))) for _ in range(45)]
    high_expl = [
        "L'équilibre hybride améliore la concentration et réduit les trajets."
        if i % 3 == 0
        else None
        for i in range(45)
    ]
    _add_bipolar_responses(s_high, q_high, claire, high_vals, high_expl, rng)
    db.session.add(
        ActivityEvent(
            user_id=claire.id,
            type=ACTIVITY_PASSPORT_GENERATED,
            survey_id=s_high.id,
            created_at=utcnow() - timedelta(hours=5),
        )
    )

    # 2. Bipolar - Moderate consensus (45 responses around 62)
    s_mod, q_mod, _ = _add_survey_with_question(
        claire,
        title="Sondage Bipolaire — Semaine de 4 jours",
        description="Évaluation de l'adhésion à une réduction du temps de travail hebdomadaire.",
        category="Travail",
        question_text="Faut-il généraliser la semaine de 4 jours sans baisse de salaire ?",
        question_type="bipolar",
        left_label="Maintenir 5 jours",
        right_label="Passer à 4 jours",
        published_days_ago=12,
    )
    mod_vals = [max(0, min(100, rng.gauss(62, 16))) for _ in range(45)]
    _add_bipolar_responses(s_mod, q_mod, claire, mod_vals, [None] * 45, rng)

    # 3. Bipolar - Clearly polarized bimodal (50 responses: 25 low + 25 high) with explanations for Opinion Battle
    s_pol, q_pol, _ = _add_survey_with_question(
        claire,
        title="Sondage Bipolaire — IA générative en entreprise",
        description="Débat polarisé sur l'automatisation des tâches créatives et analytiques par l'IA.",
        category="Technologie",
        question_text="L'intégration massive de l'IA générative est-elle bénéfique ou risquée ?",
        question_type="bipolar",
        left_label="Risque majeur (encadrer)",
        right_label="Opportunité majeure (accélérer)",
        published_days_ago=9,
    )
    left_reasons = [
        "Risque de perte de savoir-faire critique et de dépendance aux modèles opaques.",
        "La confidentialité des données internes reste insuffisamment garantie.",
        "Il faut d'abord former les équipes et poser un cadre éthique strict.",
    ]
    right_reasons = [
        "Gains de productivité immédiats sur la rédaction, le code et la synthèse.",
        "Ne pas adopter l'IA maintenant crée un retard compétitif difficile à rattraper.",
        "L'IA libère du temps pour les décisions stratégiques à forte valeur ajoutée.",
    ]
    pol_vals = []
    pol_expl = []
    for i in range(25):
        pol_vals.append(max(0, min(100, rng.gauss(15, 7))))
        pol_expl.append(left_reasons[i % len(left_reasons)])
    for i in range(25):
        pol_vals.append(max(0, min(100, rng.gauss(85, 7))))
        pol_expl.append(right_reasons[i % len(right_reasons)])
    _add_bipolar_responses(s_pol, q_pol, claire, pol_vals, pol_expl, rng)

    # 4. Bipolar - Few responses (6 responses, below n >= 30 polarization gate)
    s_few, q_few, _ = _add_survey_with_question(
        thomas,
        title="Sondage Bipolaire — Mobilité urbaine douce",
        description="Consultation préliminaire sur la piétonnisation du centre-ville.",
        category="Écologie",
        question_text="Faut-il restreindre l'accès automobile en centre-ville ?",
        question_type="bipolar",
        left_label="Accès voiture préservé",
        right_label="Centre 100% piéton",
        published_days_ago=3,
    )
    _add_bipolar_responses(s_few, q_few, thomas, [20, 35, 50, 65, 80, 90], [None] * 6, rng, max_days_ago=3)

    # 5. Multiple choice
    s_mc, q_mc, opts_mc = _add_survey_with_question(
        claire,
        title="Sondage QCM — Priorités produit T3",
        description="Arbitrage des fonctionnalités prioritaires pour le prochain trimestre.",
        category="Produit",
        question_text="Quelle fonctionnalité doit être livrée en priorité au T3 ?",
        question_type="multiple_choice",
        options=[
            "Export PDF avancé",
            "Mode hors-ligne mobile",
            "Intégration Slack & Teams",
            "Tableaux de bord temps réel",
        ],
        published_days_ago=8,
    )
    weights_mc = [0.38, 0.17, 0.20, 0.25]
    for i in range(35):
        chosen = rng.choices(opts_mc, weights=weights_mc, k=1)[0]
        r = Response(
            survey_id=s_mc.id,
            participation_token_hash=_token_hash(f"demo-mc-{i}"),
            submitted_at=utcnow() - timedelta(days=rng.randint(0, 7)),
        )
        db.session.add(r)
        db.session.flush()
        db.session.add(Vote(response_id=r.id, question_id=q_mc.id, option_id=chosen.id))

    # 6. Yes / No
    s_yn, q_yn, opts_yn = _add_survey_with_question(
        thomas,
        title="Sondage Oui/Non — Passage à l'open source",
        description="Décision communautaire sur la publication du SDK sous licence MIT.",
        category="Technologie",
        question_text="Souhaitez-vous que le SDK client soit publié en open source ?",
        question_type="yes_no",
        published_days_ago=7,
    )
    for i in range(30):
        chosen = opts_yn[0] if i < 23 else opts_yn[1]
        r = Response(
            survey_id=s_yn.id,
            participation_token_hash=_token_hash(f"demo-yn-{i}"),
            submitted_at=utcnow() - timedelta(days=rng.randint(0, 6)),
        )
        db.session.add(r)
        db.session.flush()
        db.session.add(Vote(response_id=r.id, question_id=q_yn.id, option_id=chosen.id))

    # 7. Ranking
    s_rk, q_rk, opts_rk = _add_survey_with_question(
        claire,
        title="Sondage Classement — Critères d'achat responsable",
        description="Hiérarchisation des critères de sélection des fournisseurs.",
        category="Écologie",
        question_text="Classez ces critères du plus important (1) au moins important (4) :",
        question_type="ranking",
        options=[
            "Empreinte carbone certifiée",
            "Transparence de la chaîne locale",
            "Durabilité et réparabilité",
            "Prix compétitif",
        ],
        published_days_ago=6,
    )
    for i in range(25):
        perm = list(opts_rk)
        rng.shuffle(perm)
        r = Response(
            survey_id=s_rk.id,
            participation_token_hash=_token_hash(f"demo-rk-{i}"),
            submitted_at=utcnow() - timedelta(days=rng.randint(0, 5)),
        )
        db.session.add(r)
        db.session.flush()
        for rank_idx, opt in enumerate(perm, start=1):
            db.session.add(
                Vote(response_id=r.id, question_id=q_rk.id, option_id=opt.id, numeric_value=float(rank_idx))
            )

    # 8. Open-ended
    s_op, q_op, _ = _add_survey_with_question(
        thomas,
        title="Sondage Libre — Améliorer la vie de campus",
        description="Recueil de propositions concrètes des étudiants et enseignants.",
        category="Éducation",
        question_text="Quelle amélioration concrète aurait le plus d'impact sur le campus ?",
        question_type="open_ended",
        published_days_ago=5,
    )
    open_samples = [
        "Ouvrir la bibliothèque plus tard le soir pendant les examens.",
        "Installer davantage de prises électriques et de bornes wifi rapides.",
        "Proposer des repas végétariens abordables au restaurant universitaire.",
        "Créer des salles de travail collaboratif réservables en ligne.",
        "Améliorer l'isolation thermique des amphithéâtres en hiver.",
        "Développer des navettes électriques entre la gare et le campus.",
        "Mettre en place un espace de mentorat entre promotions.",
        "Augmenter le nombre de fontaines à eau et de parkings vélos sécurisés.",
        "Simplifier l'accès aux ressources numériques et aux logiciels de recherche.",
        "Organiser plus d'ateliers pratiques avec des intervenants industriels.",
        "Étendre les horaires de la bibliothèque le samedi matin.",
        "Améliorer la signalétique et l'accessibilité des bâtiments.",
    ]
    for i, text_val in enumerate(open_samples):
        r = Response(
            survey_id=s_op.id,
            participation_token_hash=_token_hash(f"demo-op-{i}"),
            submitted_at=utcnow() - timedelta(days=rng.randint(0, 4)),
        )
        db.session.add(r)
        db.session.flush()
        db.session.add(Vote(response_id=r.id, question_id=q_op.id, text_value=text_val))

    # 9. Blind survey (published, results hidden until closed)
    s_bl, q_bl, _ = _add_survey_with_question(
        claire,
        title="Sondage Aveugle — Évaluation de la réforme interne",
        description="Les résultats restent masqués pendant la collecte pour éviter tout biais de conformité.",
        category="Gouvernance",
        question_text="Quel est votre niveau d'adhésion à la nouvelle gouvernance ?",
        question_type="bipolar",
        left_label="Désaccord total",
        right_label="Soutien total",
        is_blind=True,
        published_days_ago=4,
    )
    _add_bipolar_responses(
        s_bl,
        q_bl,
        claire,
        [rng.gauss(58, 18) for _ in range(15)],
        [None] * 15,
        rng,
        max_days_ago=4,
        log_recent_events=False,
    )

    # 10. Anonymous survey
    s_an, q_an, _ = _add_survey_with_question(
        claire,
        title="Sondage Anonyme — Qualité de vie au travail",
        description="Participation sans compte ni traçabilité utilisateur grâce au jeton anonyme.",
        category="Travail",
        question_text="Comment évaluez-vous votre charge de travail actuelle ?",
        question_type="bipolar",
        left_label="Surcharge critique",
        right_label="Charge parfaitement maîtrisée",
        is_anonymous=True,
        published_days_ago=5,
    )
    _add_bipolar_responses(
        s_an,
        q_an,
        claire,
        [rng.gauss(64, 14) for _ in range(20)],
        [None] * 20,
        rng,
        max_days_ago=5,
    )

    # 11. 3 Dated Waves for Opinion Evolution
    wave_specs = [
        ("Baromètre Confiance Numérique — Vague 1", "Vague 1 (Janvier)", 60, 42.0),
        ("Baromètre Confiance Numérique — Vague 2", "Vague 2 (Février)", 30, 56.0),
        ("Baromètre Confiance Numérique — Vague 3", "Vague 3 (Mars)", 5, 71.0),
    ]
    root_wave_id = None
    for idx_w, (w_title, w_label, days_ago, target_mean) in enumerate(wave_specs):
        s_w, q_w, _ = _add_survey_with_question(
            claire,
            title=w_title,
            description="Suivi longitudinal de la confiance des équipes envers les outils numériques.",
            category="Société",
            question_text="Quel est votre niveau de confiance dans les outils numériques déployés ?",
            question_type="bipolar",
            left_label="Méfiance",
            right_label="Confiance élevée",
            parent_survey_id=root_wave_id,
            wave_label=w_label,
            published_days_ago=days_ago,
        )
        if idx_w == 0:
            root_wave_id = s_w.id
        vals = [max(0, min(100, rng.gauss(target_mean, 11))) for _ in range(25)]
        _add_bipolar_responses(
            s_w,
            q_w,
            claire,
            vals,
            [None] * 25,
            rng,
            max_days_ago=min(days_ago, 6),
            log_recent_events=(idx_w == 2),
        )

    db.session.commit()
    return {
        "skipped": False,
        "demo_surveys": Survey.query.filter_by(is_demo=True).count(),
        "demo_users": [u["email"] for u in DEMO_USERS],
    }


def main():
    parser = argparse.ArgumentParser(description="Seed Polaris demo data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing is_demo=True records before re-seeding.",
    )
    args = parser.parse_args()

    app = create_app(os.getenv("FLASK_ENV", "development"))
    with app.app_context():
        db.create_all()
        result = seed_demo_data(reset=args.reset)
        print("=== Polaris Demo Seed ===")
        print(f"Status: {'already seeded (skipped)' if result['skipped'] else 'seeded'}")
        print(f"Total demo surveys: {result['demo_surveys']}")
        print("Demo accounts:")
        for u in DEMO_USERS:
            print(f"  - {u['username']} | {u['email']} | password: {u['password']}")


if __name__ == "__main__":
    main()
