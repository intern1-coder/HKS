from uuid import UUID

from pydantic import Field

from app.schemas.common import Out, Role, Schema


class LoginRequest(Schema):
    email: str
    password: str = Field(max_length=256)


class Me(Out):
    id: UUID
    email: str
    full_name: str
    phone: str | None
    role: Role
    permissions: list[str]


class LoginResponse(Out):
    csrf_token: str
    user: Me
