from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status

from app.access_control import COLLECTION_ROLES, User
from app.auth import get_current_user

router = APIRouter()


@router.get("/me")
def me(user: Annotated[User, Depends(get_current_user)]):
    return {
        "username": user.username,
        "role": user.role,
        "matters": sorted(user.matters),
        "collections": sorted(c for c, roles in COLLECTION_ROLES.items() if user.role in roles),
    }

@router.get("/collections/{role}")
def collections_for_role(role: str, user: Annotated[User, Depends(get_current_user)]):
    if role != user.role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="You can only view collections for your own role")
    return {"role": role,
            "collections": sorted(c for c, roles in COLLECTION_ROLES.items() if role in roles)}
