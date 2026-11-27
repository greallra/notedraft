from pydantic import BaseModel, Field


class DraftRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    client_name: str = Field(default="", max_length=50)
    minutes: int | None = Field(default=None, ge=1, le=480)
