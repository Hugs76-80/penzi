EDUCATION = (
    "Primary",
    "Secondary",
    "Certificate",
    "Diploma",
    "Graduate",
    "Postgraduate",
)
MARITAL_STATUS = ("single", "married", "divorced", "widowed", "separated")
RELIGION = ("Christian", "Muslim", "Hindu", "Traditional", "No religion", "Other")
ETHNICITY = (
    "Kikuyu",
    "Luhya",
    "Luo",
    "Kalenjin",
    "Kamba",
    "Kisii",
    "Mijikenda",
    "Meru",
    "Embu",
    "Maasai",
    "Turkana",
    "Somali",
    "Taita",
    "Teso",
    "Swahili",
    "Kuria",
    "Mbeere",
    "Tharaka",
    "Pokot",
    "Samburu",
    "Borana",
    "Rendille",
    "Orma",
    "Pokomo",
    "Arab",
    "Asian",
    "European",
    "Other",
)

# Alternative spellings, written in lower case, mapped to the listed value.
EDUCATION_ALIASES = {
    "degree": "Graduate",
    "bachelor": "Graduate",
    "bachelors": "Graduate",
    "masters": "Postgraduate",
    "phd": "Postgraduate",
}
MARITAL_STATUS_ALIASES = {
    "widow": "widowed",
    "widower": "widowed",
    "divorcee": "divorced",
}
RELIGION_ALIASES = {
    "islam": "Muslim",
    "christianity": "Christian",
    "none": "No religion",
}
ETHNICITY_ALIASES = {
    "gusii": "Kisii",
    "luyia": "Luhya",
    "abaluhya": "Luhya",
}

_NAME_PUNCTUATION = " '-."
_ASCII_DIGITS = "0123456789"


def clean_text(text: str) -> str:
    return " ".join(text.split())


def capitalise_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def title_case_words(text: str) -> str:
    words = []
    for word in text.split(" "):
        parts = [part[:1].upper() + part[1:].lower() for part in word.split("-")]
        words.append("-".join(parts))
    return " ".join(words)


def has_only_name_characters(text: str, allow_digits: bool = False) -> bool:
    if not any(ch.isalpha() for ch in text):
        return False
    for ch in text:
        if ch.isalpha() or ch in _NAME_PUNCTUATION:
            continue
        if allow_digits and ch in _ASCII_DIGITS:
            continue
        return False
    return True


def is_safe_free_text(text: str) -> bool:
    return text.isprintable() and "<" not in text and ">" not in text


def match_option(
    value: str,
    options: tuple[str, ...],
    aliases: dict[str, str] | None = None,
) -> str | None:
    key = clean_text(value).casefold()
    for option in options:
        if option.casefold() == key:
            return option
    if aliases:
        return aliases.get(key)
    return None