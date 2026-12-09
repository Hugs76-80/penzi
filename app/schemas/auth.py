from pydantic import BaseModel, Field


class SignupRequest(BaseModel):
    phone: str = Field(max_length=32)
    email: str = Field(max_length=254)


class SignupVerify(SignupRequest):
    code: str = Field(max_length=12)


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
