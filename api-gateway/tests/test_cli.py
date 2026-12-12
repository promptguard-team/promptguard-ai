import pytest
from sqlalchemy import select

from app.cli import UserNotFoundError, run, set_role
from app.models import User, UserRole


async def _register(client, email):
    resp = await client.post(
        "/auth/register", json={"email": email, "password": "secret123"}
    )
    assert resp.status_code == 201


async def _role_of(app, email):
    async with app.state.sessionmaker() as session:
        result = await session.execute(select(User.role).where(User.email == email))
        return result.scalar_one()


async def test_set_role_promotes_and_demotes(app, client):
    await _register(client, "boss@example.com")

    await set_role(app.state.sessionmaker, "boss@example.com", UserRole.ciso)
    assert await _role_of(app, "boss@example.com") is UserRole.ciso

    await set_role(app.state.sessionmaker, "boss@example.com", UserRole.chat_user)
    assert await _role_of(app, "boss@example.com") is UserRole.chat_user


async def test_set_role_matches_email_case_insensitively(app, client):
    await _register(client, "boss@example.com")

    await set_role(app.state.sessionmaker, "Boss@Example.COM", UserRole.ciso)

    assert await _role_of(app, "boss@example.com") is UserRole.ciso


async def test_set_role_unknown_email_raises(app):
    with pytest.raises(UserNotFoundError):
        await set_role(app.state.sessionmaker, "nobody@example.com", UserRole.ciso)


async def test_run_returns_1_and_names_the_email_on_unknown_user(app, capsys):
    code = await run(["set-role", "nobody@example.com", "ciso"], app.state.sessionmaker)

    assert code == 1
    assert "nobody@example.com" in capsys.readouterr().err


async def test_run_rejects_an_unknown_role(app):
    with pytest.raises(SystemExit) as exc:
        await run(["set-role", "boss@example.com", "admin"], app.state.sessionmaker)
    assert exc.value.code == 2


async def test_ciso_headers_fixture_is_a_ciso(client, ciso_headers):
    resp = await client.get("/auth/me", headers=ciso_headers)

    assert resp.status_code == 200
    assert resp.json()["role"] == "ciso"


# --- create-user -----------------------------------------------------------

from app.cli import UserExistsError, create_user  # noqa: E402
from app.core.security import verify_password  # noqa: E402


async def _user_of(app, email):
    async with app.state.sessionmaker() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()


async def test_create_user_stores_a_chat_user_with_a_hashed_password(app):
    await create_user(app.state.sessionmaker, "New.Hire@Example.com", "secret123")

    user = await _user_of(app, "new.hire@example.com")
    assert user is not None
    assert user.role is UserRole.chat_user
    assert user.hashed_password != "secret123"
    assert verify_password("secret123", user.hashed_password)


async def test_create_user_can_set_the_ciso_role(app):
    await create_user(
        app.state.sessionmaker, "boss@example.com", "secret123", role=UserRole.ciso
    )

    assert await _role_of(app, "boss@example.com") is UserRole.ciso


async def test_create_user_rejects_a_duplicate_email(app):
    await create_user(app.state.sessionmaker, "dup@example.com", "secret123")

    with pytest.raises(UserExistsError):
        await create_user(app.state.sessionmaker, "DUP@example.com", "another123")


async def test_create_user_rejects_a_short_password(app):
    with pytest.raises(ValueError):
        await create_user(app.state.sessionmaker, "short@example.com", "1234567")

    assert await _user_of(app, "short@example.com") is None


async def test_run_create_user_reads_the_password_from_the_environment(
    app, client, monkeypatch, capsys
):
    monkeypatch.setenv("PROMPTGUARD_PASSWORD", "secret123")

    code = await run(["create-user", "cli@example.com"], app.state.sessionmaker)

    assert code == 0
    assert "cli@example.com" in capsys.readouterr().out
    resp = await client.post(
        "/auth/login", json={"email": "cli@example.com", "password": "secret123"}
    )
    assert resp.status_code == 200


async def test_run_create_user_returns_1_on_duplicate_email(app, monkeypatch, capsys):
    monkeypatch.setenv("PROMPTGUARD_PASSWORD", "secret123")
    await create_user(app.state.sessionmaker, "dup@example.com", "secret123")

    code = await run(["create-user", "dup@example.com"], app.state.sessionmaker)

    assert code == 1
    assert "dup@example.com" in capsys.readouterr().err
