from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InboxMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    direction: str  # "IN" = sent by this person, "OUT" = sent to them
    text: str
    created_at: datetime


class InboxResult(BaseModel):
    messages: list[InboxMessage]
