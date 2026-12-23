"""Autenticação: hash de senha, token JWT e usuário logado."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from . import models
from .database import PROJECT_ROOT, get_db

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = int(os.getenv("LIFE_MANAGER_TOKEN_HOURS", "24"))
PBKDF2_ITERATIONS = 600_000


def _load_secret_key() -> str:
    """Usa a variável de ambiente; se não houver, gera uma chave e salva em .secret_key."""
    env = os.getenv("LIFE_MANAGER_SECRET")
    if env:
        return env
    path = PROJECT_ROOT / ".secret_key"
    if path.exists():
        return path.read_text().strip()
    key = secrets.token_urlsafe(48)
    path.write_text(key)
    return key


SECRET_KEY = _load_secret_key()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ---------- Senhas ----------
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    return hmac.compare_digest(check.hex(), digest)


# ---------- Tokens ----------
def account_fingerprint(user: models.User) -> str:
    """Marca única da conta, que vai dentro do token.

    Só o id não basta: o SQLite pode reaproveitar o id de uma conta apagada.
    O hash da senha tem um sal aleatório, então nunca se repete entre contas.
    """
    return hmac.new(SECRET_KEY.encode(), user.password_hash.encode(), hashlib.sha256).hexdigest()


def create_access_token(user: models.User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS)
    return jwt.encode(
        {"sub": str(user.id), "fp": account_fingerprint(user), "exp": expire},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> models.User:
    """Dependência usada nas rotas protegidas: devolve o usuário dono do token."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido ou expirado. Faça login novamente.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
        fingerprint = str(payload["fp"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized
    user = db.get(models.User, user_id)
    if not user or not hmac.compare_digest(fingerprint.encode(), account_fingerprint(user).encode()):
        raise unauthorized
    return user
