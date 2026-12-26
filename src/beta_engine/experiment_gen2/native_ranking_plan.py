"""Bind an explicit ranking plan to creation Preview, confirmation and cold load."""
import json

from beta_engine.domain.rankings.publication_timeline import RankingTimeline
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def read_timeline(document):
    raw = document.provenance.get("synthetic_ordinary_input")
    if not isinstance(raw, dict) or "ranking_timeline" not in raw:
        return None
    return RankingTimeline.model_validate_json(json.dumps(raw["ranking_timeline"]))


def validity_exceptions(portfolio, clock):
    return [
        {"edition_id": row.edition_id, "weeks": row.result_validity_weeks,
         "default_weeks": clock.weeks_per_year}
        for row in portfolio.editions
        if getattr(row, "result_validity_weeks", None) not in (None, clock.weeks_per_year)
    ]


def preview_plan(document, portfolio, clock):
    from beta_engine.experiment_gen2.native_entry_declines import declares_entry_choices
    from beta_engine.experiment_gen2.native_entry_portfolio import OpeningPortfolioEdition, PhasePortfolioEdition
    from beta_engine.experiment_gen2.ordinary_template_package import check_opening_document

    timeline = read_timeline(document)
    overrides = validity_exceptions(portfolio, clock)
    needs_selection = any(
        isinstance(row, (OpeningPortfolioEdition, PhasePortfolioEdition))
        or getattr(row, "main_close_declines", None) is not None
        or getattr(row, "joint_entry", None) is not None
        or getattr(getattr(row, "qualification_seed_rule", None), "main_binding", None) is not None
        or getattr(getattr(row, "qualification_seed_rule", None), "qualification_fill_policy", None) is not None
        for row in portfolio.editions
    )
    if timeline or overrides or needs_selection or declares_entry_choices(document):
        check_opening_document(document)
    review = {}
    if timeline:
        timeline.require_clock(clock)
        review["official_changes"] = timeline.preview()
    if overrides:
        review["nonannual_results"] = overrides
    return timeline, review


def verify_plan(version, portfolio, root, origin):
    timeline = read_timeline(version)
    expected = {}
    if timeline:
        timeline.require_clock(root.week.calendar)
        expected["official_changes"] = timeline.preview()
        actual = [(item.effective_week, item.ranking) for item in root.policies]
        planned = [(root.week, timeline.at(root.week))]
        planned.extend((c.effective_week, c.ranking) for c in timeline.changes if c.effective_week.ordinal)
        if actual != planned or root.rankings[0].policy != planned[0][1]:
            raise G2IntegrityError("Official publication plan differs from the frozen package")
    overrides = validity_exceptions(portfolio, root.week.calendar)
    if overrides:
        expected["nonannual_results"] = overrides
    if origin.get("ranking_review") != (expected or None):
        raise G2IntegrityError("Official ranking review differs from the frozen package")
