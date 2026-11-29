"""User account endpoints  ->  /api/users/*

  POST /register  create an account        POST /login   get a JWT
  GET /me         own profile              PATCH /me     edit profile
  PATCH /me/password   change password     DELETE /me    delete account

`POST /login` is what the Next.js frontend calls to sign users in.
"""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from fastapi import APIRouter, Depends, HTTPException, status

from app.user_sharding.repository import (
    UserAlreadyExistsError,
    UserRepositoryError,
    create_user,
)
from app.user_sharding.schemas import UserCreate, UserResponse
from fastapi.security import OAuth2PasswordRequestForm

from app.user_sharding.auth import create_access_token
from app.user_sharding.repository import authenticate_user
from app.user_sharding.schemas import TokenResponse, UserLogin

from app.user_sharding.auth import get_current_user
from app.user_sharding.repository import get_user_by_email
from app.user_sharding.repository import update_user_profile
from app.user_sharding.schemas import UserProfileUpdate
from app.user_sharding.repository import (
    change_user_password,
    delete_user_account,
)
from app.user_sharding.schemas import PasswordChange, AccountDelete

router = APIRouter(
    prefix="/api/users",
    tags=["User Sharding"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(user_data: UserCreate):
    try:
        return create_user(user_data)

    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create user.",
        ) from exc


@router.post("/login", response_model=TokenResponse)
def login_user(user_data: UserLogin):
    try:
        user = authenticate_user(user_data)
    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not authenticate user.",
        ) from exc

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        user_id=user.id,
        email=user.email,
    )

    return TokenResponse(access_token=access_token)


@router.post("/token", response_model=TokenResponse, include_in_schema=False)
def login_for_swagger(form_data: OAuth2PasswordRequestForm = Depends()):
    """Form-based login used by Swagger's Authorize button.

    Swagger sends application/x-www-form-urlencoded with `username` and
    `password`. Put your EMAIL in the `username` field.
    """
    try:
        user = authenticate_user(
            UserLogin(email=form_data.username, password=form_data.password)
        )
    except ValueError as exc:  # invalid email format
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not authenticate user.",
        ) from exc

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=create_access_token(user_id=user.id, email=user.email)
    )


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: dict = Depends(get_current_user),
):
    try:
        user = get_user_by_email(current_user["email"])
    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve user profile.",
        ) from exc

    if user is None or user.id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or token is no longer valid.",
        )

    return user


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    profile_data: UserProfileUpdate,
    current_user: dict = Depends(get_current_user),
):
    try:
        user = update_user_profile(
            email=current_user["email"],
            full_name=profile_data.full_name,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not update user profile.",
        ) from exc

    if user is None or user.id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return user



@router.patch("/me/password")
def change_my_password(
    password_data: PasswordChange,
    current_user: dict = Depends(get_current_user),
):
    if password_data.current_password == password_data.new_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="New password must differ from current password.",
        )

    try:
        changed = change_user_password(
            email=current_user["email"],
            current_password=password_data.current_password,
            new_password=password_data.new_password,
        )
    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not change password.",
        ) from exc

    if not changed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect or user was not found.",
        )

    return {"message": "Password changed successfully."}



@router.delete("/me", status_code=status.HTTP_200_OK)
def delete_my_account(
    delete_data: AccountDelete,
    current_user: dict = Depends(get_current_user),
):
    try:
        deleted = delete_user_account(
            email=current_user["email"],
            current_password=delete_data.current_password,
        )
    except UserRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete account.",
        ) from exc

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect or user was not found.",
        )

    return {"message": "Account deleted successfully."}