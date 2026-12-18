"""Shared pytest fixtures for Nestly Sprint 1 API and authorization tests."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_repository, get_token_verifier
from app.core.config import Settings
from app.core.security import ApiError, AuthenticatedIdentity
from app.main import create_app
from app.schemas.auth import ApartmentSummary, CurrentUserResponse, UserRole
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintResponse,
    ComplaintStatus,
)

APT_A101 = "11111111-1111-4111-8111-111111111101"
APT_B201 = "11111111-1111-4111-8111-111111111201"
RESIDENT_1_ID = "aaaa1111-1111-4111-8111-111111111111"
RESIDENT_2_ID = "bbbb2222-2222-4222-8222-222222222222"
ADMIN_ID = "cccc3333-3333-4333-8333-333333333333"
SECURITY_ID = "dddd4444-4444-4444-8444-444444444444"
TECHNICIAN_ID = "eeee5555-5555-4555-8555-555555555555"


@dataclass
class InMemoryTestRepository:
    """Deterministic in-memory repository used strictly for isolated unit/API tests."""

    profiles: dict[str, CurrentUserResponse] = field(default_factory=dict)
    apartments: dict[str, ApartmentSummary] = field(default_factory=dict)
    complaints: list[ComplaintResponse] = field(default_factory=list)

    def get_user_profile(
        self,
        user_id: str,
        email: str | None,
        access_token: str | None = None,
    ) -> CurrentUserResponse | None:
        profile = self.profiles.get(user_id)
        if profile is None:
            return None
        return profile.model_copy(update={"email": email or profile.email})

    def is_active_resident_of(
        self,
        user_id: str,
        apartment_id: str,
        access_token: str | None = None,
    ) -> bool:
        profile = self.profiles.get(user_id)
        if profile is None:
            return False
        return any(apt.id == apartment_id for apt in profile.apartments)

    def create_complaint(
        self,
        resident_id: str,
        apartment_id: str,
        category: ComplaintCategory,
        description: str,
        priority: ComplaintPriority,
        access_token: str | None = None,
    ) -> ComplaintResponse:
        now = datetime.now(timezone.utc)
        apt = self.apartments.get(apartment_id)
        label = f"Block {apt.block} · {apt.unit_number}" if apt else None
        record = ComplaintResponse(
            id=str(uuid4()),
            resident_id=resident_id,
            apartment_id=apartment_id,
            apartment_label=label,
            category=category,
            description=description,
            priority=priority,
            ai_suggested_priority=None,
            status=ComplaintStatus.SUBMITTED,
            created_at=now,
            updated_at=now,
        )
        self.complaints.insert(0, record)
        return record

    def list_complaints(
        self,
        resident_id: str | None,
        complaint_status: ComplaintStatus | None,
        category: ComplaintCategory | None,
        limit: int,
        offset: int,
        access_token: str | None = None,
    ) -> tuple[list[ComplaintResponse], int]:
        filtered = self.complaints
        if resident_id is not None:
            filtered = [c for c in filtered if c.resident_id == resident_id]
        if complaint_status is not None:
            filtered = [c for c in filtered if c.status == complaint_status]
        if category is not None:
            filtered = [c for c in filtered if c.category == category]
        total = len(filtered)
        return filtered[offset : offset + limit], total

    def get_complaint_by_id(
        self,
        complaint_id: str,
        access_token: str | None = None,
    ) -> ComplaintResponse | None:
        for item in self.complaints:
            if item.id == complaint_id:
                return item
        return None


class FakeTokenVerifier:
    """Maps static test tokens to verified user identities."""

    TOKEN_MAP = {
        "token-resident-1": (RESIDENT_1_ID, "resident1@nestly.local"),
        "token-resident-2": (RESIDENT_2_ID, "resident2@nestly.local"),
        "token-admin": (ADMIN_ID, "admin@nestly.local"),
        "token-security": (SECURITY_ID, "security@nestly.local"),
        "token-technician": (TECHNICIAN_ID, "tech1@nestly.local"),
    }

    def verify(self, token: str, settings: Settings) -> AuthenticatedIdentity:
        if token not in self.TOKEN_MAP:
            raise ApiError(
                status_code=401,
                detail="Invalid or expired authentication token.",
                error_code="INVALID_TOKEN",
            )
        user_id, email = self.TOKEN_MAP[token]
        return AuthenticatedIdentity(user_id=user_id, email=email, access_token=token)


@pytest.fixture
def test_repo() -> InMemoryTestRepository:
    """Populate a clean multi-role community dataset for each test."""
    now = datetime.now(timezone.utc)
    apt_a101 = ApartmentSummary(
        id=APT_A101, block="A", unit_number="101", status="occupied", relationship="owner"
    )
    apt_b201 = ApartmentSummary(
        id=APT_B201, block="B", unit_number="201", status="occupied", relationship="tenant"
    )

    repo = InMemoryTestRepository(
        apartments={APT_A101: apt_a101, APT_B201: apt_b201},
        profiles={
            RESIDENT_1_ID: CurrentUserResponse(
                id=RESIDENT_1_ID,
                email="resident1@nestly.local",
                role=UserRole.RESIDENT,
                display_name="Aarav Mehta",
                created_at=now,
                apartments=[apt_a101],
            ),
            RESIDENT_2_ID: CurrentUserResponse(
                id=RESIDENT_2_ID,
                email="resident2@nestly.local",
                role=UserRole.RESIDENT,
                display_name="Maya Lin",
                created_at=now,
                apartments=[apt_b201],
            ),
            ADMIN_ID: CurrentUserResponse(
                id=ADMIN_ID,
                email="admin@nestly.local",
                role=UserRole.ADMIN,
                display_name="Priya Nair",
                created_at=now,
                apartments=[],
            ),
            SECURITY_ID: CurrentUserResponse(
                id=SECURITY_ID,
                email="security@nestly.local",
                role=UserRole.SECURITY,
                display_name="Gate Desk Alpha",
                created_at=now,
                apartments=[],
            ),
            TECHNICIAN_ID: CurrentUserResponse(
                id=TECHNICIAN_ID,
                email="tech1@nestly.local",
                role=UserRole.TECHNICIAN,
                display_name="Carlos Rivera",
                created_at=now,
                apartments=[],
            ),
        },
    )
    return repo


@pytest.fixture
def client(test_repo: InMemoryTestRepository) -> TestClient:
    """Create FastAPI TestClient wired to fake verifier and test repository."""
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: test_repo
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier()
    return TestClient(app)
