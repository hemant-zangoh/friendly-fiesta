"""Request and response contracts for workspace authentication (CAST-24)."""

from __future__ import annotations

from typing import Annotated, List

from pydantic import BaseModel, ConfigDict, Field, field_validator

Password = Annotated[
    str,
    Field(min_length=12, max_length=128),
]
Token = Annotated[str, Field(min_length=32, max_length=256)]
DisplayName = Annotated[str, Field(min_length=1, max_length=120)]
EmailAddress = Annotated[
    str,
    Field(
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]


class AuthModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterRequest(AuthModel):
    email: EmailAddress
    display_name: DisplayName
    password: Password

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class VerifyRequest(AuthModel):
    token: Token


class SignInRequest(AuthModel):
    email: EmailAddress
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class ForgotPasswordRequest(AuthModel):
    email: EmailAddress

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class ResetPasswordRequest(AuthModel):
    token: Token
    password: Password


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    email_verified: bool


class MembershipResponse(BaseModel):
    organization_id: str
    organization_name: str
    role_id: str
    role_name: str
    permissions: List[str]


class SessionResponse(BaseModel):
    id: str
    expires_at: str


class AuthStateResponse(BaseModel):
    user: UserResponse
    memberships: List[MembershipResponse]
    session: SessionResponse


class AuthAcceptedResponse(BaseModel):
    message: str
