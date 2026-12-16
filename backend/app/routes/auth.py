from typing import Annotated
import logging

from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import authenticate, create_access_token

from app.schemas import TokenResponse

from app.auth import oauth2_scheme, revoke_token
from app.core.config import ALGORITHM, JWT_SECRET
import jwt

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> TokenResponse:
    user = authenticate(form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    logger.info(f"User logged in: {user.username}")
    return TokenResponse(access_token=create_access_token(user), token_type="bearer")


@router.post("/logout")
def logout(token: Annotated[str, Depends(oauth2_scheme)]) -> dict[str, str]:
    claims = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
    revoke_token(claims)
    return {"status": "logged out"}