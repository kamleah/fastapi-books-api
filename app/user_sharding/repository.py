
"""User database operations: register, authenticate (Argon2 password hashes), update
profile, change password, delete account.
"""
from argon2 import PasswordHasher
from argon2.exceptions import HashingError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.user_sharding.database import (
    get_user_shard_id,
    get_user_shard_session,
)
from app.user_sharding.models import User
from app.user_sharding.schemas import UserCreate
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from app.user_sharding.database import (
    get_user_shard_id,
    get_user_shard_session,
)
from app.user_sharding.schemas import UserLogin

password_hasher = PasswordHasher()


class UserAlreadyExistsError(Exception):
    pass


class UserRepositoryError(Exception):
    pass


def create_user(user_data: UserCreate) -> User:
    # Normalize the email consistently before routing and saving.
    email = str(user_data.email).strip().casefold()
    shard_id = get_user_shard_id(email)

    try:
        password_hash = password_hasher.hash(user_data.password)
    except HashingError as exc:
        raise UserRepositoryError("Could not secure the password.") from exc

    try:
        with get_user_shard_session(email) as session:
            existing_user = session.scalar(
                select(User).where(User.email == email)
            )

            if existing_user is not None:
                raise UserAlreadyExistsError(
                    "A user with this email already exists."
                )

            user = User(
                email=email,
                password_hash=password_hash,
                full_name=user_data.full_name.strip(),
            )
            session.add(user)

            try:
                session.commit()
                session.refresh(user)
            except IntegrityError as exc:
                session.rollback()
                raise UserAlreadyExistsError(
                    "A user with this email already exists."
                ) from exc

            # Return the detached ORM object; expire_on_commit=False
            # allows its already-loaded fields to remain accessible.
            return user

    except (UserAlreadyExistsError, UserRepositoryError):
        raise
    except SQLAlchemyError as exc:
        raise UserRepositoryError(
            f"Database operation failed for user shard {shard_id}."
        ) from exc



def authenticate_user(user_data: UserLogin) -> User | None:
    """Find the user on their email shard and verify their password."""
    email = str(user_data.email).strip().casefold()

    try:
        with get_user_shard_session(email) as session:
            user = session.scalar(
                select(User).where(User.email == email)
            )

            if user is None:
                return None

            try:
                password_hasher.verify(
                    user.password_hash,
                    user_data.password,
                )
            except (
                VerifyMismatchError,
                VerificationError,
                InvalidHashError,
            ):
                return None

            if password_hasher.check_needs_rehash(user.password_hash):
                user.password_hash = password_hasher.hash(
                    user_data.password
                )
                session.commit()

            return user

    except SQLAlchemyError as exc:
        raise UserRepositoryError(
            "Could not authenticate user."
        ) from exc



def get_user_by_email(email: str) -> User | None:
    """Fetch a user from the shard assigned to their email."""
    normalized_email = email.strip().casefold()

    try:
        with get_user_shard_session(normalized_email) as session:
            return session.scalar(
                select(User).where(User.email == normalized_email)
            )
    except SQLAlchemyError as exc:
        raise UserRepositoryError(
            "Could not retrieve user profile."
        ) from exc



def update_user_profile(email: str, full_name: str) -> User | None:
    """Update a user's profile on their assigned shard."""
    normalized_email = email.strip().casefold()
    normalized_name = full_name.strip()

    if len(normalized_name) < 2:
        raise ValueError("Full name must contain at least 2 characters.")

    try:
        with get_user_shard_session(normalized_email) as session:
            user = session.scalar(
                select(User).where(User.email == normalized_email)
            )

            if user is None:
                return None

            user.full_name = normalized_name
            session.commit()
            session.refresh(user)
            return user

    except SQLAlchemyError as exc:
        raise UserRepositoryError(
            "Could not update user profile."
        ) from exc



def change_user_password(
    email: str,
    current_password: str,
    new_password: str,
) -> bool:
    """Change a user's password after verifying the current password."""
    normalized_email = email.strip().casefold()

    try:
        with get_user_shard_session(normalized_email) as session:
            user = session.scalar(
                select(User).where(User.email == normalized_email)
            )

            if user is None:
                return False

            try:
                password_hasher.verify(
                    user.password_hash,
                    current_password,
                )
            except (
                VerifyMismatchError,
                VerificationError,
                InvalidHashError,
            ):
                return False

            user.password_hash = password_hasher.hash(new_password)
            session.commit()
            return True

    except SQLAlchemyError as exc:
        raise UserRepositoryError(
            "Could not change user password."
        ) from exc


def delete_user_account(email: str, current_password: str) -> bool:
    """Delete a user after verifying the current password."""
    normalized_email = email.strip().casefold()

    try:
        with get_user_shard_session(normalized_email) as session:
            user = session.scalar(
                select(User).where(User.email == normalized_email)
            )

            if user is None:
                return False

            try:
                password_hasher.verify(
                    user.password_hash,
                    current_password,
                )
            except (
                VerifyMismatchError,
                VerificationError,
                InvalidHashError,
            ):
                return False

            session.delete(user)
            session.commit()
            return True

    except SQLAlchemyError as exc:
        raise UserRepositoryError(
            "Could not delete user account."
        ) from exc
