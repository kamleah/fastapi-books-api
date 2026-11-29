from pydantic import BaseModel, ConfigDict


class AuthorSummary(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)

class AuthorResponse(BaseModel):
    id: int
    name: str
    email: str | None = None

    model_config = ConfigDict(from_attributes=True)