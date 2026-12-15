from pydantic import BaseModel, Field


class SignupRequest(BaseModel):
    phone: str = Field(max_length=32)
    email: str = Field(max_length=254)


class SignupVerify(SignupRequest):
    code: str = Field(max_length=12)
    google_credential: str | None = Field(default=None, max_length=4096)


class SigninRequest(BaseModel):
    phone: str = Field(max_length=32)


class SigninVerify(SigninRequest):
    code: str = Field(max_length=12)


class CodeSent(BaseModel):
    ok: bool = True
    resend_in: int


class AccountOut(BaseModel):
    phone: str
    email: str


class GoogleCredential(BaseModel):
    credential: str = Field(max_length=4096)


class GoogleEmail(BaseModel):
    email: str


class AuthConfig(BaseModel):
    google_client_id: str
    
class MeOut(AccountOut):
    google_linked: bool