"""Rotas de cadastro, login e conta do usuário."""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth, models, schemas
from ..database import get_db

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(data: schemas.UserCreate, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise HTTPException(status_code=409, detail="Este e-mail já está cadastrado")
    user = models.User(name=data.name, email=email, password_hash=auth.hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=schemas.Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Envie `username` (seu e-mail) e `password` como formulário. Devolve o token de acesso."""
    user = db.scalar(select(models.User).where(models.User.email == form.username.lower()))
    if not user or not auth.verify_password(form.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return schemas.Token(access_token=auth.create_access_token(user.id))


@router.get("/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(auth.get_current_user)):
    return user


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    """Apaga a conta e todos os dados do usuário."""
    for model in (models.Income, models.Expense, models.Event):
        for item in db.scalars(select(model).where(model.user_id == user.id)):
            db.delete(item)
    for goal in db.scalars(select(models.Goal).where(models.Goal.user_id == user.id)):
        db.delete(goal)  # aportes vão junto (cascade)
    db.delete(user)
    db.commit()
