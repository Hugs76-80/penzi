import pytest

from app.config import settings
from app.core import templates
from app.handlers import _match_replies as match_replies
from app.handlers import match, next_page
from app.models.user import RegistrationStage
from app.services.matching import MatchError
from tests.helpers import ME, add_searcher, add_user, add_women

CODE = settings.shortcode
SEARCH = ["26-30", "Nairobi"]


def lines(users):
    return [templates.MatchLine(u.name, u.age, u.phone) for u in users]


def by_age(users):
    return sorted(users, key=lambda u: (u.age, u.id))


def texts(result):
    return [r.text for r in result]


def test_search_by_an_unregistered_sender_gets_the_welcome(db):
    result = match.handle(db, ME, SEARCH)
    assert texts(result) == [templates.welcome(CODE)]
    assert [r.to for r in result] == [ME]


def test_search_before_finishing_details_is_refused(db):
    add_searcher(db, stage=RegistrationStage.STARTED)
    assert texts(match.handle(db, ME, SEARCH)) == [templates.match_not_ready(CODE)]


def test_unreadable_search_gets_the_format_message(db):
    add_searcher(db)
    result = match.handle(db, ME, ["26"])
    assert texts(result) == [templates.match_format_error(CODE)]


def test_impossible_ages_get_the_age_message(db):
    add_searcher(db)
    result = match.handle(db, ME, ["30-26", "Nairobi"])
    assert texts(result) == [templates.match_age_range_invalid(18, 99)]


def test_a_search_with_nobody_gets_the_no_matches_message(db):
    add_searcher(db)
    result = match.handle(db, ME, ["26-30", "Kisumu"])
    assert texts(result) == [templates.no_matches(CODE)]


def test_a_search_sends_the_count_and_then_the_first_page(db):
    add_searcher(db)
    women = by_age(add_women(db, 5))
    result = match.handle(db, ME, SEARCH)
    assert [r.to for r in result] == [ME, ME]
    assert texts(result) == [
        templates.match_count(5, 3, "Female", CODE),
        templates.match_page(lines(women[:3]), 2, "Female", CODE),
    ]


def test_a_single_match_is_counted_and_listed(db):
    add_searcher(db)
    woman = add_user(db)
    result = match.handle(db, ME, SEARCH)
    assert texts(result) == [
        templates.match_count(1, 1, "Female", CODE),
        templates.match_page(lines([woman]), 0, "Female", CODE),
    ]


def test_a_woman_searching_is_shown_men(db):
    add_searcher(db, gender="Female")
    man = add_user(db, gender="Male")
    result = match.handle(db, ME, SEARCH)
    assert texts(result) == [
        templates.match_count(1, 1, "Male", CODE),
        templates.match_page(lines([man]), 0, "Male", CODE),
    ]


def test_next_by_an_unregistered_sender_gets_the_welcome(db):
    assert texts(next_page.handle(db, ME, [])) == [templates.welcome(CODE)]


def test_next_before_finishing_details_is_refused(db):
    add_searcher(db, stage=RegistrationStage.STARTED)
    assert texts(next_page.handle(db, ME, [])) == [templates.match_not_ready(CODE)]


def test_next_before_any_search_says_so(db):
    add_searcher(db)
    assert texts(next_page.handle(db, ME, [])) == [templates.no_search_yet(CODE)]


def test_next_sends_the_following_pages_and_then_runs_out(db):
    add_searcher(db)
    women = by_age(add_women(db, 7))
    match.handle(db, ME, SEARCH)
    second = next_page.handle(db, ME, [])
    third = next_page.handle(db, ME, [])
    fourth = next_page.handle(db, ME, [])
    page = templates.match_page
    assert texts(second) == [page(lines(women[3:6]), 1, "Female", CODE)]
    assert texts(third) == [page(lines(women[6:]), 0, "Female", CODE)]
    assert texts(fourth) == [templates.no_more_matches(CODE)]


def test_next_after_an_empty_search_has_nothing_to_send(db):
    add_searcher(db)
    match.handle(db, ME, ["26-30", "Kisumu"])
    assert texts(next_page.handle(db, ME, [])) == [templates.no_more_matches(CODE)]


@pytest.mark.parametrize("error", list(MatchError))
def test_every_match_error_has_a_message(error):
    assert match_replies.error_text(error, CODE)
