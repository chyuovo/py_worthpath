"""Integration fixtures are only opened when a test explicitly requests them."""

import secrets
import uuid

import httpx
import pytest
from mysql_support import API_URL
from sqlalchemy import delete

from app.auth import hash_password
from app.database import transaction
from app.models import Icon, User


@pytest.fixture
def users():
    created = []
    clients = []
    try:
        for _ in range(2):
            name = "py_migration_" + uuid.uuid4().hex[:16]
            password = secrets.token_urlsafe(24)
            with transaction(write=True) as s:
                u = User(username=name, passwordHash=hash_password(password))
                s.add(u)
                s.flush()
                created.append((u.id, name))
            c = httpx.Client(
                base_url=API_URL,
                headers={"Origin": "http://localhost:5173"},
                timeout=30,
            )
            clients.append(c)
            res = c.post("/auth/login", json={"username": name, "password": password})
            assert res.status_code == 201, res.text
            assert c.cookies.get("wp_session")
        yield clients
    finally:
        for c in clients:
            c.close()
        if created:
            with transaction(write=True) as s:
                for id, name in created:
                    s.execute(
                        delete(Icon).where(Icon.ownerId == id, Icon.shared.is_(False))
                    )
                    s.execute(delete(User).where(User.id == id, User.username == name))
