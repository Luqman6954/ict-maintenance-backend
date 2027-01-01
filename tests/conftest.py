import os
import subprocess
import sys

from pathlib import Path
from uuid import uuid4

import pytest

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]

config = dotenv_values(
    ROOT / ".env",
    interpolate=False
)

test_url = make_url(
    config["DATABASE_URL"]
).set(
    database="ict_maintenance_test"
)

if test_url.host not in (
    "localhost", "127.0.0.1", "::1"
):
    raise RuntimeError(
        "Tests must target the local PostgreSQL server"
    )

os.environ["DATABASE_URL"] = (
    test_url.render_as_string(hide_password=False)
)


# Import the application only after selecting the test database.
from app.main import app
from app.db.session import engine, get_db
from app.core.security import hash_password
from app.models.user import User


if engine.url.database != "ict_maintenance_test":
    raise RuntimeError(
        "Refusing to run tests against a non-test database"
    )


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database():

    with engine.connect() as connection:

        database = connection.scalar(
            text("SELECT current_database()")
        )

        assert database == "ict_maintenance_test"

    subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "upgrade",
            "head"
        ],
        cwd=ROOT,
        env=os.environ.copy(),
        check=True
    )


@pytest.fixture
def db_connection():

    with engine.connect() as connection:

        transaction = connection.begin()

        try:
            yield connection

        finally:
            transaction.rollback()


@pytest.fixture
def db(db_connection):

    with Session(
        bind=db_connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False
    ) as session:

        yield session


@pytest.fixture
def client(db_connection):

    def override_get_db():

        with Session(
            bind=db_connection,
            join_transaction_mode="create_savepoint",
            autoflush=False,
            expire_on_commit=False
        ) as session:

            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:

        with TestClient(app) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.pop(
            get_db, None
        )


@pytest.fixture
def admin(db):

    password = "Development-Test-123!"

    user = User(
        full_name="Test Administrator",
        email=f"admin-{uuid4().hex[:10]}@example.com",
        password_hash=hash_password(password),
        role="ADMIN",
        is_active=True
    )

    db.add(user)
    db.commit()

    return {
        "id": str(user.id),
        "email": user.email,
        "password": password
    }


@pytest.fixture
def admin_headers(client, admin):

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": admin["email"],
            "password": admin["password"]
        }
    )

    assert response.status_code == 200

    return {
        "Authorization": (
            "Bearer " + response.json()["access_token"]
        )
    }
