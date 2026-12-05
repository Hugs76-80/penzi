from app.core import templates
from app.services import registration
from app.services.matching import MatchError, MatchOutcome


def error_text(error: MatchError, code: str) -> str:
    if error == MatchError.NOT_REGISTERED:
        return templates.welcome(code)
    if error == MatchError.NOT_READY:
        return templates.match_not_ready(code)
    if error == MatchError.BAD_FORMAT:
        return templates.match_format_error(code)
    if error == MatchError.AGE_OUT_OF_RANGE:
        return templates.match_age_range_invalid(
            registration.MIN_AGE, registration.MAX_AGE
        )
    if error == MatchError.NO_SEARCH_YET:
        return templates.no_search_yet(code)
    raise ValueError(f"Unhandled match error: {error}")


def page_text(outcome: MatchOutcome, code: str) -> str:
    lines = [templates.MatchLine(p.name, p.age, p.phone) for p in outcome.people]
    return templates.match_page(lines, outcome.remaining, outcome.found_gender, code)