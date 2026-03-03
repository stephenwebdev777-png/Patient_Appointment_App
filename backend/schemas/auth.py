from pydantic import BaseModel, EmailStr

from models.user import UserRole


class LoginRequest(BaseModel):
    username: str  # email or phone
    password: str


class LoginResponse(BaseModel):
    id: int
    name: str
    role: UserRole


class PatientSelfRegisterRequest(BaseModel):
    name: str
    email: EmailStr | None = None
    phone: str
    password: str

