from pydantic import BaseModel, ConfigDict, Field


class IncomingSMS(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    sender: str | None = Field(default=None, alias="from", min_length=1)
    text: str = Field(max_length=1000)


class Reply(BaseModel):
    to: str
    text: str


class SMSResult(BaseModel):
    replies: list[Reply]
