from dataclasses import dataclass

from app.utils.phone import display_phone


@dataclass(frozen=True)
class Words:
    person: str
    plural: str
    subject_pronoun: str
    object_pronoun: str
    possessive: str
    reflexive: str


_MALE = Words("man", "men", "He", "him", "his", "himself")
_FEMALE = Words("lady", "ladies", "She", "her", "her", "herself")


def words_for(gender: str) -> Words:
    return _FEMALE if gender.strip().lower() == "female" else _MALE


def first_name(full_name: str) -> str:
    parts = full_name.split()
    return parts[0] if parts else ""


@dataclass(frozen=True)
class Profile:
    name: str
    age: int
    county: str
    town: str
    phone: str
    education: str | None = None
    profession: str | None = None
    marital_status: str | None = None
    religion: str | None = None
    ethnicity: str | None = None


@dataclass(frozen=True)
class MatchLine:
    name: str
    age: int
    phone: str


def _search_hint(code: str, example_town: str) -> str:
    return (
        f"To search for a MPENZI, SMS match#age#town to {code} "
        "and meet the person of your dreams.\n"
        f"E.g., match#23-25#{example_town}"
    )


def welcome(code: str) -> str:
    return (
        "Welcome to our dating service with 6000 potential dating partners!\n"
        f"To register SMS start#name#age#gender#county#town to {code}.\n"
        "E.g., start#John Doe#26#Male#Nakuru#Naivasha"
    )


def profile_created(name: str, code: str) -> str:
    return (
        f"Your profile has been created successfully {first_name(name)}.\n"
        "SMS details#levelOfEducation#profession#maritalStatus#religion"
        f"#ethnicity to {code}.\n"
        "E.g. details#diploma#driver#single#christian#mijikenda"
    )


def registered_with_initial_details(code: str) -> str:
    return (
        "You were registered for dating with your initial details.\n"
        + _search_hint(code, "Nairobi")
    )


def ask_for_description(code: str) -> str:
    return (
        "This is the last stage of registration.\n"
        "SMS a brief description of yourself to "
        f"{code} starting with the word MYSELF.\n"
        "E.g., MYSELF chocolate, lovely, sexy etc."
    )


def registration_complete(code: str) -> str:
    return "You are now registered for dating.\n" + _search_hint(code, "Kisumu")


def match_count(total: int, shown: int, found_gender: str, code: str) -> str:
    w = words_for(found_gender)
    if total == 1:
        head = (
            f"We have 1 {w.person} who matches your choice! "
            "We will send you the details shortly."
        )
    else:
        head = (
            f"We have {total} {w.plural} who match your choice! "
            f"We will send you details of {shown} of them shortly."
        )
    return (
        f"{head}\n"
        f"To get more details about a {w.person}, "
        f"SMS {w.possessive} number e.g., 0722010203 to {code}"
    )


def match_page(
    lines: list[MatchLine], remaining: int, found_gender: str, code: str
) -> str:
    w = words_for(found_gender)
    rows = [f"{x.name} aged {x.age}, {display_phone(x.phone)}." for x in lines]
    if remaining > 0:
        noun = w.person if remaining == 1 else w.plural
        rows.append(
            f"Send NEXT to {code} to receive details of the remaining "
            f"{remaining} {noun}"
        )
    else:
        rows.append(
            "That's all the matches for this search. "
            f"SMS match#age#town to {code} to search again."
        )
    return "\n".join(rows)


def profile_details(p: Profile) -> str:
    parts = [f"{p.name} aged {p.age}", f"{p.county} County", f"{p.town} town"]
    optional = [p.education, p.profession, p.marital_status, p.religion, p.ethnicity]
    parts += [value for value in optional if value]
    return (
        f"{', '.join(parts)}. "
        f"Send DESCRIBE {display_phone(p.phone)} "
        f"to get more details about {first_name(p.name)}."
    )


def interest_notice(
    target_name: str,
    requester_name: str,
    requester_age: int,
    requester_county: str,
    requester_gender: str,
    code: str,
) -> str:
    w = words_for(requester_gender)
    return (
        f"Hi {first_name(target_name)}, a {w.person} called "
        f"{first_name(requester_name)} is interested in you "
        "and requested your details.\n"
        f"{w.subject_pronoun} is aged {requester_age} based in {requester_county}.\n"
        f"Do you want to know more about {w.object_pronoun}? Send YES to {code}"
    )


def description_reply(name: str, gender: str, description: str) -> str:
    w = words_for(gender)
    return f"{first_name(name)} describes {w.reflexive} as {description}"


def unknown_command(code: str) -> str:
    return (
        "Sorry, we did not understand that.\n"
        f"To register SMS start#name#age#gender#county#town to {code}.\n"
        f"To search SMS match#age#town to {code}."
 )
def start_format_error(code: str) -> str:
    return (
        "We could not read your registration.\n"
        f"Please SMS start#name#age#gender#county#town to {code}.\n"
        "E.g., start#John Doe#26#Male#Nakuru#Naivasha"
    )


def start_text_too_long() -> str:
    return "Your name, county or town is too long. Please shorten it and try again."


def invalid_age(min_age: int, max_age: int) -> str:
    return f"Age must be a number from {min_age} to {max_age}. Please try again."


def invalid_gender() -> str:
    return "Gender must be Male or Female. Please try again."


def already_registered_started(name: str, code: str) -> str:
    return (
        f"You are already registered, {first_name(name)}.\n"
        "To add more details SMS details#levelOfEducation#profession"
        f"#maritalStatus#religion#ethnicity to {code}, "
        "or search with match#age#town."
    )


def already_registered_details_done(name: str, code: str) -> str:
    return (
        f"You are already registered, {first_name(name)}.\n"
        "To finish, SMS a brief description of yourself to "
        f"{code} starting with the word MYSELF."
    )


def already_registered_complete(name: str, code: str) -> str:
    return (
        f"You are already registered, {first_name(name)}.\n"
        f"To search for a MPENZI, SMS match#age#town to {code}."
    )
def details_format_error(code: str) -> str:
    return (
        "We could not read your details.\n"
        "Please SMS details#levelOfEducation#profession#maritalStatus#religion"
        f"#ethnicity to {code}.\n"
        "E.g. details#diploma#driver#single#christian#mijikenda"
    )


def details_text_too_long() -> str:
    return "One of your details is too long. Please shorten it and try again."


def details_updated(code: str) -> str:
    return (
        "Your details have been updated.\n"
        f"To search for a MPENZI, SMS match#age#town to {code}."
    )
def start_invalid_characters() -> str:
    return (
        "Names and places can only contain letters, spaces, hyphens and "
        "apostrophes. Please try again."
    )


def invalid_education(options: tuple[str, ...]) -> str:
    return f"Education must be one of: {', '.join(options)}. Please try again."


def invalid_marital_status(options: tuple[str, ...]) -> str:
    return f"Marital status must be one of: {', '.join(options)}. Please try again."


def invalid_religion(options: tuple[str, ...]) -> str:
    return f"Religion must be one of: {', '.join(options)}. Please try again."


def invalid_ethnicity() -> str:
    return "We did not recognise that community. Please check the spelling, or send Other."


def invalid_profession() -> str:
    return (
        "Profession can only contain letters, spaces, hyphens and "
        "apostrophes. Please try again."
    )


def description_format_error() -> str:
    return (
        "Please add a short description after the word MYSELF.\n"
        "E.g., MYSELF chocolate, lovely, sexy etc."
    )


def description_too_long(max_length: int) -> str:
    return (
        "Your description is too long. "
        f"Please keep it to {max_length} characters or fewer."
    )


def description_invalid_characters() -> str:
    return (
        "Your description contains characters we cannot accept, "
        "such as < or >. Please try again."
    )


def description_updated(code: str) -> str:
    return (
        "Your description has been updated.\n"
        f"To search for a MPENZI, SMS match#age#town to {code}."
    )
def not_available_yet() -> str:
    return "That feature is not available yet. Please try again soon."

def match_not_ready(code: str) -> str:
    return (
        "Please finish your registration before searching.\n"
        "SMS details#levelOfEducation#profession#maritalStatus#religion"
        f"#ethnicity to {code}."
    )


def match_format_error(code: str) -> str:
    return (
        "We could not read your search.\n"
        f"Please SMS match#age#town to {code}.\n"
        "E.g., match#23-25#Nairobi"
    )


def match_age_range_invalid(min_age: int, max_age: int) -> str:
    return (
        f"Ages must be from {min_age} to {max_age}, "
        "with the first not higher than the second. E.g., 23-25."
    )


def no_matches(code: str) -> str:
    return (
        "We could not find anyone for that search. "
        f"Try a wider age range or another place: SMS match#age#town to {code}."
    )


def no_search_yet(code: str) -> str:
    return (
        "You have not searched yet. "
        f"SMS match#age#town to {code} to find a MPENZI."
    )


def no_more_matches(code: str) -> str:
    return (
        "There are no more matches for this search. "
        f"SMS match#age#town to {code} to search again."
    )

def lookup_not_found() -> str:
    return "We could not find that number. Please check it and try again."


def lookup_own_number() -> str:
    return "That is your own number. SMS another person's number to get their details."


def describe_format_error() -> str:
    return "Please SMS DESCRIBE followed by the number. E.g., DESCRIBE 0722010203"


def describe_not_allowed() -> str:
    return "Please SMS their number first to get their details, then send DESCRIBE."


def no_description(first_name: str) -> str:
    return f"{first_name} has not added a description yet."


def no_requests(code: str) -> str:
    return f"You have no requests waiting. SMS match#age#town to {code} to find a MPENZI."


def otp_sms(code: str, minutes: int) -> str:
    return (
        f"Penzi: your code is {code}. It expires in {minutes} minutes. "
        "Never share it with anyone."
    )


def welcome_email_subject() -> str:
    return "Welcome to Penzi"


def welcome_email_body(phone: str) -> str:
    return (
        "Karibu Penzi!\n\n"
        f"Your account for {phone} is ready. Open the app and send start# to begin.\n\n"
        "Looking for your favourite hello and hardest goodbye."
    )


def whatsapp_link(phone: str) -> str:
    """wa.me wants the full number in digits only, which is how phones are stored."""
    return f"https://wa.me/{phone}"


def whatsapp_line(phone: str) -> str:
    return f"Continue on WhatsApp: {whatsapp_link(phone)}"


def accepted_notice(accepter_name: str, accepter_phone: str) -> str:
    return (
        f"Good news! {first_name(accepter_name)} accepted your request.\n"
        + whatsapp_line(accepter_phone)
    )