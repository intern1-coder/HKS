from uuid import UUID

from app.schemas.common import Out, Role, Schema


class LoginRequest(Schema):
    email: str
    password: str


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
