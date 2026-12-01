import pytest

from app.models.user import User
from app.services import profile_rules as rules


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("  a   b ", "a b"), ("a\n b\t c", "a b c"), ("", "")],
)
def test_clean_text_collapses_whitespace(raw, expected):
    assert rules.clean_text(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("tall, dark", "Tall, dark"),
        ("", ""),
        ("Already", "Already"),
        ("ICT lover", "ICT lover"),
    ],
)
def test_capitalise_first_changes_only_the_first_letter(raw, expected):
    assert rules.capitalise_first(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("jamal jalang'o", "Jamal Jalang'o"),
        ("JAMAL JALANG'O", "Jamal Jalang'o"),
        ("uasin gishu", "Uasin Gishu"),
        ("taita-taveta", "Taita-Taveta"),
        ("murang'a", "Murang'a"),
        ("nairobi", "Nairobi"),
        ("", ""),
    ],
)
def test_title_case_words_capitalises_every_word(raw, expected):
    assert rules.title_case_words(raw) == expected


@pytest.mark.parametrize(
    "text",
    ["Jamal Jalang'o", "Taita-Taveta", "St. Mary", "Mary-Anne", "Zo\u00eb"],
)
def test_names_with_letters_and_simple_punctuation_are_accepted(text):
    assert rules.has_only_name_characters(text)


@pytest.mark.parametrize(
    "text",
    ["Jamal2", "<script>", "Jamal; DROP TABLE", "", "...", "Jamal\u00b2", "a_b"],
)
def test_names_with_anything_else_are_refused(text):
    assert not rules.has_only_name_characters(text)


@pytest.mark.parametrize(
    ("text", "allow_digits", "expected"),
    [("Section 58", True, True), ("Section 58", False, False), ("58", True, False)],
)
def test_digits_are_only_allowed_when_asked_for(text, allow_digits, expected):
    assert rules.has_only_name_characters(text, allow_digits) is expected


@pytest.mark.parametrize(
    "text",
    [
        "tall, dark and handsome",
        "I love #music",
        "chocolate, lovely, sexy etc.",
        "kind & caring",
        "loves music \U0001F642",
    ],
)
def test_ordinary_descriptions_are_safe(text):
    assert rules.is_safe_free_text(text)


@pytest.mark.parametrize("text", ["<b>hi</b>", "a\x00b", "a\x07b", "a > b"])
def test_markup_and_control_characters_are_not_safe(text):
    assert not rules.is_safe_free_text(text)


@pytest.mark.parametrize(
    ("options", "aliases", "typed", "expected"),
    [
        (rules.EDUCATION, rules.EDUCATION_ALIASES, "diploma", "Diploma"),
        (rules.EDUCATION, rules.EDUCATION_ALIASES, "  GRADUATE ", "Graduate"),
        (rules.EDUCATION, rules.EDUCATION_ALIASES, "degree", "Graduate"),
        (rules.EDUCATION, rules.EDUCATION_ALIASES, "PhD", "Postgraduate"),
        (rules.EDUCATION, rules.EDUCATION_ALIASES, "kindergarten", None),
        (rules.EDUCATION, rules.EDUCATION_ALIASES, "", None),
        (rules.MARITAL_STATUS, rules.MARITAL_STATUS_ALIASES, "Divorced", "divorced"),
        (rules.MARITAL_STATUS, rules.MARITAL_STATUS_ALIASES, "widow", "widowed"),
        (rules.MARITAL_STATUS, rules.MARITAL_STATUS_ALIASES, "complicated", None),
        (rules.RELIGION, rules.RELIGION_ALIASES, "islam", "Muslim"),
        (rules.RELIGION, rules.RELIGION_ALIASES, "no  religion", "No religion"),
        (rules.RELIGION, rules.RELIGION_ALIASES, "NONE", "No religion"),
        (rules.RELIGION, rules.RELIGION_ALIASES, "pastafarian", None),
        (rules.ETHNICITY, rules.ETHNICITY_ALIASES, "somali", "Somali"),
        (rules.ETHNICITY, rules.ETHNICITY_ALIASES, "GUSII", "Kisii"),
        (rules.ETHNICITY, rules.ETHNICITY_ALIASES, "unknown tribe", None),
    ],
)
def test_options_are_matched_ignoring_case_and_spacing(options, aliases, typed, expected):
    assert rules.match_option(typed, options, aliases) == expected


def test_every_option_fits_its_database_column():
    columns = User.__table__.c
    pairs = [
        (rules.EDUCATION, columns.education),
        (rules.MARITAL_STATUS, columns.marital_status),
        (rules.RELIGION, columns.religion),
        (rules.ETHNICITY, columns.ethnicity),
    ]
    for options, column in pairs:
        assert all(len(option) <= column.type.length for option in options)


def test_every_alias_points_at_a_listed_option():
    pairs = [
        (rules.EDUCATION, rules.EDUCATION_ALIASES),
        (rules.MARITAL_STATUS, rules.MARITAL_STATUS_ALIASES),
        (rules.RELIGION, rules.RELIGION_ALIASES),
        (rules.ETHNICITY, rules.ETHNICITY_ALIASES),
    ]
    for options, aliases in pairs:
        assert set(aliases.values()) <= set(options)
        assert all(key == key.casefold() for key in aliases)


def test_no_list_contains_the_same_option_twice():
    for options in (rules.EDUCATION, rules.MARITAL_STATUS, rules.RELIGION, rules.ETHNICITY):
        assert len({option.casefold() for option in options}) == len(options)


def test_the_pdf_examples_are_all_valid_choices():
    for typed, options in [
        ("diploma", rules.EDUCATION),
        ("graduate", rules.EDUCATION),
        ("single", rules.MARITAL_STATUS),
        ("divorced", rules.MARITAL_STATUS),
        ("christian", rules.RELIGION),
        ("muslim", rules.RELIGION),
        ("mijikenda", rules.ETHNICITY),
        ("somali", rules.ETHNICITY),
        ("kamba", rules.ETHNICITY),
    ]:
        assert rules.match_option(typed, options) is not None