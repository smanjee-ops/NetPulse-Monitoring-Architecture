from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=1, max_length=1024)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    role: Literal['admin', 'viewer']
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal['bearer'] = 'bearer'