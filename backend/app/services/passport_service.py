"""Decision Passport JSON summary and ReportLab/Matplotlib PDF report generator."""

import io
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.app.config import (
    PDF_CHART_DPI,
    PDF_CHART_FIG_HEIGHT,
    PDF_CHART_FIG_WIDTH,
    PDF_IMAGE_HEIGHT_INCH,
    PDF_IMAGE_WIDTH_INCH,
    PDF_MARGIN_INCH,
    STAT_ROUND_DECIMALS,
)
from backend.app.services.analytics_service import get_survey_results
from backend.app.services.battle_service import get_opinion_battle
from backend.app.services.consensus_service import get_survey_consensus
from backend.app.utils.time import utcnow


DATA_SOURCE_NOTE = (
    "All data, metrics, and statistical observations in this Decision Passport "
    "come directly from real records stored on the Polaris platform."
)


def _generate_observations(survey_meta, total_responses, consensus_data, merged_questions):
    """Build deterministic statistical observations grounded solely in computed numbers."""
    observations = []
    q_count = len(merged_questions)

    if total_responses == 0:
        observations.append(
            f"No responses have been recorded yet across the {q_count} question(s) in this survey."
        )
        return observations

    observations.append(
        f"Survey '{survey_meta['title']}' recorded {total_responses} total response(s) "
        f"across {q_count} question(s)."
    )

    overall_score = consensus_data.get("overall_score")
    overall_class = consensus_data.get("overall_classification")
    if overall_score is not None:
        observations.append(
            f"Overall bipolar consensus score is {overall_score}/100 ({overall_class})."
        )

    for q in merged_questions:
        q_type = q["question_type"]
        stats = q["stats"]
        if q_type == "bipolar":
            n = stats["n"]
            if n == 0:
                observations.append(f"Question '{q['text']}': 0 valid responses recorded.")
                continue
            dist = stats["distribution"]
            cons = q["consensus"]
            battle = q["opinion_comparison"]
            observations.append(
                f"Question '{q['text']}' (n={n}): mean={stats['mean']}, median={stats['median']}, "
                f"std_dev={stats['std_dev']}; distribution is {dist['left_percentage']}% "
                f"'{q['left_label']}', {dist['center_percentage']}% center, and "
                f"{dist['right_percentage']}% '{q['right_label']}'."
            )
            observations.append(f"Consensus on '{q['text']}': {cons['interpretation']}")
            strongest = battle["strongest_represented_side"]
            if strongest == "tie":
                observations.append(
                    f"Opinion comparison on '{q['text']}': sides are tied at "
                    f"{battle['side_a']['voter_count']} voter(s) each."
                )
            elif strongest in ("side_a", "side_b"):
                leader = battle[strongest]
                close_note = " (close call)" if battle["is_close_call"] else ""
                observations.append(
                    f"Opinion comparison on '{q['text']}': '{leader['label']}' holds the larger share "
                    f"at {leader['share']}% ({leader['voter_count']} voter(s)){close_note}."
                )
        elif q_type in ("multiple_choice", "yes_no"):
            if stats["n_respondents"] == 0:
                observations.append(f"Question '{q['text']}': 0 responses recorded.")
            else:
                winners = ", ".join(
                    f"'{opt['text']}' ({opt['count']} votes, {opt['percentage']}%)"
                    for opt in stats["most_selected"]
                )
                prefix = "Tied leading option(s)" if stats["is_tie"] else "Most selected option"
                observations.append(f"Question '{q['text']}': {prefix}: {winners}.")
        elif q_type == "ranking":
            if stats["n_respondents"] == 0:
                observations.append(f"Question '{q['text']}': 0 responses recorded.")
            else:
                top_opt = stats["priority_order"][0]
                observations.append(
                    f"Question '{q['text']}': top-ranked option is '{top_opt['text']}' "
                    f"(average rank {top_opt['average_rank']})."
                )
        elif q_type == "open_ended":
            observations.append(
                f"Question '{q['text']}': {stats['n']} open-ended response(s) recorded."
            )

    return observations


def build_decision_passport(survey_id, viewer_user_id=None):
    """Assemble complete Decision Passport JSON payload from existing analytics services."""
    results = get_survey_results(survey_id, viewer_user_id=viewer_user_id)
    consensus = get_survey_consensus(survey_id, viewer_user_id=viewer_user_id)

    consensus_by_qid = {q["question_id"]: q for q in consensus["questions"]}
    merged_questions = []

    for q in results["questions"]:
        q_entry = dict(q)
        if q["question_type"] == "bipolar":
            q_entry["consensus"] = consensus_by_qid.get(q["question_id"])
            battle = get_opinion_battle(
                survey_id=survey_id,
                question_id=q["question_id"],
                viewer_user_id=viewer_user_id,
            )
            q_entry["opinion_comparison"] = {
                "midpoint": battle["midpoint"],
                "center_voters": battle["center_voters"],
                "strongest_represented_side": battle["strongest_represented_side"],
                "is_tie": battle["is_tie"],
                "is_close_call": battle["is_close_call"],
                "share_gap_percentage_points": battle["share_gap_percentage_points"],
                "side_a": {
                    "label": battle["side_a"]["label"],
                    "voter_count": battle["side_a"]["voter_count"],
                    "share": battle["side_a"]["share"],
                    "mean_position": battle["side_a"]["mean_position"],
                    "std_dev": battle["side_a"]["std_dev"],
                    "argument_count": battle["side_a"]["argument_count"],
                },
                "side_b": {
                    "label": battle["side_b"]["label"],
                    "voter_count": battle["side_b"]["voter_count"],
                    "share": battle["side_b"]["share"],
                    "mean_position": battle["side_b"]["mean_position"],
                    "std_dev": battle["side_b"]["std_dev"],
                    "argument_count": battle["side_b"]["argument_count"],
                },
            }
        merged_questions.append(q_entry)

    survey_meta = results["survey"]
    total_responses = results["total_responses"]
    generated_at = utcnow().isoformat()

    observations = _generate_observations(
        survey_meta=survey_meta,
        total_responses=total_responses,
        consensus_data=consensus,
        merged_questions=merged_questions,
    )

    return {
        "survey_id": survey_meta["id"],
        "creator_id": survey_meta["creator_id"],
        "title": survey_meta["title"],
        "description": survey_meta["description"],
        "category": survey_meta["category"],
        "status": survey_meta["status"],
        "visibility": survey_meta["visibility"],
        "is_anonymous": survey_meta["is_anonymous"],
        "is_blind": survey_meta["is_blind"],
        "participants": total_responses,
        "number_of_questions": len(merged_questions),
        "consensus_summary": {
            "overall_score": consensus["overall_score"],
            "overall_classification": consensus["overall_classification"],
            "bipolar_question_count": consensus["bipolar_question_count"],
        },
        "questions": merged_questions,
        "statistical_observations": observations,
        "generated_at": generated_at,
        "data_source_note": DATA_SOURCE_NOTE,
    }


def _render_bipolar_histogram_png(question_data):
    """Render a Matplotlib Agg bar chart for a bipolar question histogram to PNG bytes."""
    histogram = question_data["stats"]["histogram"]
    centers = [round((b["bin_start"] + b["bin_end"]) / 2.0, STAT_ROUND_DECIMALS) for b in histogram]
    counts = [b["count"] for b in histogram]
    width = (histogram[0]["bin_end"] - histogram[0]["bin_start"]) * 0.85 if histogram else 8.0

    fig, ax = plt.subplots(figsize=(PDF_CHART_FIG_WIDTH, PDF_CHART_FIG_HEIGHT), dpi=PDF_CHART_DPI)
    ax.bar(centers, counts, width=width, color="#2563EB", edgecolor="#1E3A8A", alpha=0.88)

    mean_val = question_data["stats"]["mean"]
    if mean_val is not None:
        ax.axvline(mean_val, color="#DC2626", linestyle="--", linewidth=1.5, label=f"Mean: {mean_val}")
        ax.legend(loc="upper right", fontsize=8)

    ax.set_xlim(question_data["scale_min"], question_data["scale_max"])
    ax.set_title(
        f"{question_data['text']} ({question_data['left_label']}  <->  {question_data['right_label']})",
        fontsize=9,
        fontweight="bold",
    )
    ax.set_xlabel(
        f"Spectrum [{question_data['scale_min']} = {question_data['left_label']}  |  "
        f"{question_data['scale_max']} = {question_data['right_label']}]",
        fontsize=8,
    )
    ax.set_ylabel("Votes", fontsize=8)
    ax.tick_params(axis="both", labelsize=8)
    ax.yaxis.get_major_locator().set_params(integer=True)
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=PDF_CHART_DPI)
    plt.close(fig)
    buf.seek(0)
    return buf


def render_decision_passport_pdf(passport):
    """Render a Decision Passport dictionary into a formatted PDF byte buffer."""
    buffer = io.BytesIO()
    margin = PDF_MARGIN_INCH * inch
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title=f"Polaris Decision Passport - {passport['title']}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PassportTitle",
        parent=styles["Title"],
        fontSize=18,
        spaceAfter=6,
        textColor=colors.HexColor("#0F172A"),
    )
    subtitle_style = ParagraphStyle(
        "PassportSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "PassportHeading",
        parent=styles["Heading2"],
        fontSize=12,
        spaceBefore=10,
        spaceAfter=6,
        textColor=colors.HexColor("#1E3A8A"),
    )
    body_style = ParagraphStyle(
        "PassportBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        spaceAfter=4,
    )

    story = []
    # Title block
    story.append(Paragraph("POLARIS — DECISION PASSPORT", subtitle_style))
    story.append(Paragraph(passport["title"], title_style))
    if passport.get("description"):
        story.append(Paragraph(passport["description"], body_style))
    story.append(
        Paragraph(
            f"Category: {passport.get('category') or 'Uncategorized'} | "
            f"Status: {passport['status']} | Visibility: {passport['visibility']}",
            subtitle_style,
        )
    )
    story.append(Spacer(1, 6))

    # Summary table
    consensus_summary = passport["consensus_summary"]
    overall_str = (
        f"{consensus_summary['overall_score']}/100 ({consensus_summary['overall_classification']})"
        if consensus_summary["overall_score"] is not None
        else "N/A"
    )
    summary_rows = [
        ["Metric", "Value"],
        ["Participants", str(passport["participants"])],
        ["Number of Questions", str(passport["number_of_questions"])],
        ["Overall Consensus", overall_str],
        ["Generated At (UTC)", passport["generated_at"]],
    ]
    summary_table = Table(summary_rows, colWidths=[2.2 * inch, 4.3 * inch])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(summary_table)
    story.append(Spacer(1, 12))

    # Per-question breakdown + one chart per bipolar question
    story.append(Paragraph("Question Breakdown", heading_style))
    for idx, q in enumerate(passport["questions"], start=1):
        story.append(
            Paragraph(f"{idx}. {q['text']} [{q['question_type']}]", body_style)
        )
        stats = q["stats"]
        if q["question_type"] == "bipolar":
            chart_buf = _render_bipolar_histogram_png(q)
            story.append(
                Image(
                    chart_buf,
                    width=PDF_IMAGE_WIDTH_INCH * inch,
                    height=PDF_IMAGE_HEIGHT_INCH * inch,
                )
            )
            cons = q["consensus"]
            dist = stats["distribution"]
            story.append(
                Paragraph(
                    f"n={stats['n']} | Mean: {stats['mean']} | Median: {stats['median']} | "
                    f"Std Dev: {stats['std_dev']} | Consensus: {cons['score']} ({cons['classification']}) | "
                    f"Left: {dist['left_percentage']}% / Center: {dist['center_percentage']}% / "
                    f"Right: {dist['right_percentage']}%",
                    body_style,
                )
            )
        elif q["question_type"] in ("multiple_choice", "yes_no"):
            opts_summary = ", ".join(
                f"{o['text']}: {o['count']} ({o['percentage']}%)" for o in stats["options"]
            )
            story.append(Paragraph(f"Responses: {opts_summary}", body_style))
        elif q["question_type"] == "ranking":
            ranks_summary = ", ".join(
                f"{o['text']} (avg rank {o['average_rank']})"
                for o in stats["priority_order"]
            )
            story.append(Paragraph(f"Priority order: {ranks_summary}", body_style))
        elif q["question_type"] == "open_ended":
            story.append(Paragraph(f"Text responses recorded: {stats['n']}", body_style))
        story.append(Spacer(1, 6))

    # Statistical observations
    story.append(Paragraph("Statistical Observations", heading_style))
    for obs in passport["statistical_observations"]:
        story.append(Paragraph(f"• {obs}", body_style))

    def _draw_footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#64748B"))
        footer_text = (
            f"Generated {passport['generated_at']} | Data originates directly from the Polaris platform."
        )
        canvas.drawString(margin, 0.45 * inch, footer_text)
        canvas.drawRightString(letter[0] - margin, 0.45 * inch, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    buffer.seek(0)
    return buffer
