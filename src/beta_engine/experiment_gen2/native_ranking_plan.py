"""Bind an explicit ranking plan to creation Preview, confirmation and cold load."""
import json

from beta_engine.domain.canonical_records import canonical_bytes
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


def _has_entry_options(row):
    if getattr(row, "main_close_declines", None) is not None or getattr(row, "joint_entry", None) is not None:
        return True
    seed = getattr(row, "qualification_seed_rule", None)
    return (getattr(seed, "main_binding", None) is not None
            or getattr(seed, "qualification_fill_policy", None) is not None)


def _requires_selection(portfolio):
    from beta_engine.experiment_gen2.native_entry_portfolio import OpeningPortfolioEdition, PhasePortfolioEdition

    specialized = (OpeningPortfolioEdition, PhasePortfolioEdition)
    return any(isinstance(row, specialized) or _has_entry_options(row) for row in portfolio.editions)


def _ranking_review(timeline, overrides):
    review = {}
    if timeline:
        review["official_changes"] = timeline.preview()
    if overrides:
        review["nonannual_results"] = overrides
    return review


def preview_plan(document, portfolio, clock):
    from beta_engine.experiment_gen2.native_entry_declines import declares_entry_choices
    from beta_engine.experiment_gen2.ordinary_template_package import check_opening_document

    timeline = read_timeline(document)
    overrides = validity_exceptions(portfolio, clock)
    needs_selection = _requires_selection(portfolio)
    if timeline or overrides or needs_selection or declares_entry_choices(document):
        check_opening_document(document)
    if timeline:
        timeline.require_clock(clock)
    return timeline, _ranking_review(timeline, overrides)


def _verify_review(origin, expected):
    saved = origin.get("ranking_review")
    if saved is None and expected is None:
        return
    # Python equates False with 0 and 1.0 with 1. Creation fingerprints bind their JSON types.
    if saved != expected or canonical_bytes(saved) != canonical_bytes(expected):
        raise G2IntegrityError("Official ranking review differs from the frozen package")


def verify_plan(version, portfolio, root, origin):
    timeline = read_timeline(version)
    if timeline:
        timeline.require_clock(root.week.calendar)
        actual = [(item.effective_week, item.ranking) for item in root.policies]
        planned = [(root.week, timeline.at(root.week))]
        planned.extend((c.effective_week, c.ranking) for c in timeline.changes if c.effective_week.ordinal)
        if actual != planned or root.rankings[0].policy != planned[0][1]:
            raise G2IntegrityError("Official publication plan differs from the frozen package")
    overrides = validity_exceptions(portfolio, root.week.calendar)
    _verify_review(origin, _ranking_review(timeline, overrides) or None)
