"""The API for running on your own computer, signed in as a single local user."""

from app.auth import current_member
from app.main import app
from app.models import Member

app.dependency_overrides[current_member] = lambda: Member(user_id="local", email="")
