from app.core import templates
from app.models.user import User
from app.services.contact import ContactError


def first_name(user: User) -> str:
    return user.name.split()[0]


def profile_of(user: User) -> templates.Profile:
    return templates.Profile(
        name=user.name,
        age=user.age,
        county=user.county,
        town=user.town,
        phone=user.phone,
        education=user.education,
        profession=user.profession,
        marital_status=user.marital_status,
        religion=user.religion,
        ethnicity=user.ethnicity,
    )


def error_text(error: ContactError, code: str) -> str:
    if error == ContactError.NOT_REGISTERED:
        return templates.welcome(code)
    if error == ContactError.NOT_READY:
        return templates.match_not_ready(code)
    if error == ContactError.NOT_FOUND:
        return templates.lookup_not_found()
    if error == ContactError.OWN_NUMBER:
        return templates.lookup_own_number()
    if error == ContactError.BAD_FORMAT:
        return templates.describe_format_error()
    if error == ContactError.NOT_ALLOWED:
        return templates.describe_not_allowed()
    if error == ContactError.NO_REQUESTS:
        return templates.no_requests(code)
    raise ValueError(f"Unhandled contact error: {error}")
