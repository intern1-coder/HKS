from uuid import UUID

from pydantic import Field

from app.schemas.common import Out, Role, Schema


class LoginRequest(Schema):
    email: str
    password: str = Field(max_length=256)


class ChangePasswordRequest(Schema):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(max_length=256, description="Same password rules as a new account")


class Me(Out):
    id: UUID
    email: str
    full_name: str
    phone: str | None
    role: Role
    permissions: list[str]
    must_change_password: bool = Field(
        description="While true only /me, logout and change-password work"
    )


class LoginResponse(Out):
    csrf_token: str
    user: Me
