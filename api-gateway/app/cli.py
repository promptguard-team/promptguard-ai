"""Operator commands, run inside the gateway container:

    python -m app.cli create-user <email> [--role chat_user|ciso]
    python -m app.cli set-role <email> <role>

Accounts are created by an operator, not by employees: the reverse proxy
does not expose /auth/register, so the only way in is this command on the
host. The password is read from PROMPTGUARD_PASSWORD or prompted for, never
taken from the command line, so it does not land in the shell history.

Granting the ciso role is deliberately not possible over HTTP: an endpoint
would need an administrator to authorise the first administrator.
"""

import argparse
import asyncio
import getpass
import os
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.schemas import RegisterRequest
from app.core.config import get_settings
from app.core.db import build_sessionmaker
from app.core.security import hash_password
from app.models import User, UserRole

CREDENTIAL_ENV = "PROMPTGUARD_PASSWORD"


class UserNotFoundError(LookupError):
    """No account is registered under the given email."""


class UserExistsError(ValueError):
    """An account is already registered under the given email."""


async def create_user(
    sessionmaker: async_sessionmaker[AsyncSession],
    email: str,
    password: str,
    role: UserRole = UserRole.chat_user,
) -> User:
    """Create an account, applying the same validation as /auth/register.

    Raises pydantic.ValidationError (a ValueError) for a malformed email or a
    password shorter than 8 characters, and UserExistsError for a duplicate.
    """
    body = RegisterRequest(email=email, password=password)
    async with sessionmaker() as session:
        result = await session.execute(select(User).where(User.email == body.email))
        if result.scalar_one_or_none() is not None:
            raise UserExistsError(body.email)
        user = User(
            email=body.email, hashed_password=hash_password(body.password), role=role
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def set_role(
    sessionmaker: async_sessionmaker[AsyncSession], email: str, role: UserRole
) -> None:
    """Set the role of an existing user."""
    # Stored emails are lowercased at registration (api.schemas._lowercase_email).
    email = email.lower()
    async with sessionmaker() as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user is None:
            raise UserNotFoundError(email)
        user.role = role
        await session.commit()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create_parser = commands.add_parser(
        "create-user",
        help=f"create an account; password from ${CREDENTIAL_ENV} or a prompt",
    )
    create_parser.add_argument("email")
    create_parser.add_argument(
        "--role", choices=[r.value for r in UserRole], default=UserRole.chat_user.value
    )
    set_role_parser = commands.add_parser("set-role", help="grant or revoke a role")
    set_role_parser.add_argument("email")
    set_role_parser.add_argument("role", choices=[r.value for r in UserRole])
    return parser


async def run(argv: list[str], sessionmaker: async_sessionmaker[AsyncSession]) -> int:
    """Parse `argv` and execute the command against `sessionmaker`."""
    args = build_parser().parse_args(argv)
    if args.command == "create-user":
        password = os.environ.get(CREDENTIAL_ENV) or getpass.getpass("password: ")
        try:
            await create_user(sessionmaker, args.email, password, UserRole(args.role))
        except UserExistsError:
            print(f"user with email {args.email} already exists", file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"invalid input: {exc}", file=sys.stderr)
            return 1
        print(f"created {args.email} with role {args.role}")
        return 0
    try:
        await set_role(sessionmaker, args.email, UserRole(args.role))
    except UserNotFoundError:
        print(f"no user with email {args.email}", file=sys.stderr)
        return 1
    print(f"role of {args.email} set to {args.role}")
    return 0


def main() -> int:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)

    async def _run() -> int:
        try:
            return await run(sys.argv[1:], build_sessionmaker(engine))
        finally:
            await engine.dispose()

    return asyncio.run(_run())


if __name__ == "__main__":
    sys.exit(main())
