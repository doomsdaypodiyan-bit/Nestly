"""Authentication and role resolution tests."""

from types import SimpleNamespace
from fastapi.testclient import TestClient

from app.core.security import _extract_profile_metadata
from app.schemas.auth import UserRole
from tests.conftest import ADMIN_ID, APT_A101, APT_A103, SECURITY_ID


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == "AUTH_REQUIRED"


def test_me_rejects_invalid_token(client: TestClient) -> None:
    response = client.get(
        "/api/me",
        headers={"Authorization": "Bearer forged-token"},
    )
    assert response.status_code == 401
    assert response.json()["error_code"] == "INVALID_TOKEN"


def test_me_returns_server_validated_role_ignoring_client_headers(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/me",
        headers={
            "Authorization": "Bearer token-resident-1",
            "X-User-Role": "admin",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "resident"
    assert data["display_name"] == "Aarav Mehta"
    assert len(data["apartments"]) == 1
    assert data["apartments"][0]["unit_number"] == "101"


def test_profile_alias_returns_admin_role(client: TestClient) -> None:
    response = client.get(
        "/api/profile",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_profile_update_allows_display_name_and_blocks_role_field(
    client: TestClient,
) -> None:
    bad = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"role": "admin"},
    )
    assert bad.status_code == 422

    ok = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"display_name": "Aarav M.", "phone": "+1-555-9999"},
    )
    assert ok.status_code == 200
    assert ok.json()["display_name"] == "Aarav M."
    assert ok.json()["role"] == "resident"


def test_google_new_user_provisions_resident_profile_only(
    client: TestClient,
) -> None:
    first = client.get(
        "/api/me",
        headers={
            "Authorization": "Bearer token-google-new",
            "X-User-Role": "admin",
        },
    )
    assert first.status_code == 200
    payload = first.json()
    assert payload["role"] == "resident"
    assert payload["email"] == "new.google.user@gmail.com"
    assert payload["display_name"] == "Riya Sharma"
    assert payload["avatar_url"] == "https://lh3.googleusercontent.com/a/example-avatar"

    # Subsequent calls retrieve the same profile idempotently
    second = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-new"},
    )
    assert second.status_code == 200
    assert second.json()["id"] == payload["id"]
    assert second.json()["role"] == "resident"


def test_google_linked_existing_admin_preserves_role_and_profile(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-linked-admin"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "admin"
    assert data["display_name"] == "Priya Nair"


def test_extract_profile_metadata_reads_google_claims_without_role() -> None:
    fake_user = SimpleNamespace(
        user_metadata={
            "full_name": "Google User",
            "picture": "https://example.com/photo.png",
            "role": "admin",
        }
    )
    display_name, avatar_url = _extract_profile_metadata(fake_user)
    assert display_name == "Google User"
    assert avatar_url == "https://example.com/photo.png"


def test_new_google_resident_can_link_unassigned_apartment_and_submit_complaint(
    client: TestClient,
) -> None:
    me_res = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-new"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["apartments"] == []

    avail_res = client.get(
        "/api/apartments/available",
        headers={"Authorization": "Bearer token-google-new"},
    )
    assert avail_res.status_code == 200
    avail_ids = [item["id"] for item in avail_res.json()]
    assert avail_ids == [APT_A103]

    # Cannot claim an apartment already occupied by another resident
    hijack = client.post(
        "/api/apartments/link",
        headers={"Authorization": "Bearer token-google-new"},
        json={"apartment_id": APT_A101, "relationship": "owner"},
    )
    assert hijack.status_code == 409
    assert hijack.json()["error_code"] == "APARTMENT_ALREADY_OCCUPIED"

    # Can claim an unassigned vacant apartment
    linked = client.post(
        "/api/apartments/link",
        headers={"Authorization": "Bearer token-google-new"},
        json={"apartment_id": APT_A103, "relationship": "tenant"},
    )
    assert linked.status_code == 200
    assert len(linked.json()["apartments"]) == 1
    assert linked.json()["apartments"][0]["id"] == APT_A103
    assert linked.json()["apartments"][0]["relationship"] == "tenant"

    # Cannot self-link a second apartment
    second = client.post(
        "/api/apartments/link",
        headers={"Authorization": "Bearer token-google-new"},
        json={"apartment_id": APT_A103, "relationship": "owner"},
    )
    assert second.status_code == 409
    assert second.json()["error_code"] == "APARTMENT_ALREADY_LINKED"

    # Can now submit a maintenance complaint for the newly linked unit
    complaint = client.post(
        "/api/complaints",
        headers={"Authorization": "Bearer token-google-new"},
        json={
            "category": "plumbing",
            "priority": "medium",
            "apartment_id": APT_A103,
            "description": "Bathroom faucet leaks continuously when closed.",
        },
    )
    assert complaint.status_code == 201
    assert complaint.json()["apartment_id"] == APT_A103


def test_admin_can_assign_occupied_apartment_to_another_resident(
    client: TestClient,
) -> None:
    me_res = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-google-new"},
    )
    new_user_id = me_res.json()["id"]

    forbidden = client.post(
        "/api/apartments/assign",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"resident_id": new_user_id, "apartment_id": APT_A101, "relationship": "family"},
    )
    assert forbidden.status_code == 403

    res_forbidden = client.get(
        "/api/residents",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res_forbidden.status_code == 403

    res_list = client.get(
        "/api/residents",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert res_list.status_code == 200
    assert any(r["id"] == new_user_id for r in res_list.json())

    assigned = client.post(
        "/api/apartments/assign",
        headers={"Authorization": "Bearer token-admin"},
        json={"resident_id": new_user_id, "apartment_id": APT_A101, "relationship": "family"},
    )
    assert assigned.status_code == 200
    assert any(apt["id"] == APT_A101 for apt in assigned.json()["apartments"])


def test_legacy_technician_role_maps_to_maintenance() -> None:
    assert UserRole("technician") == UserRole.MAINTENANCE
    assert UserRole("maintenance") == UserRole.MAINTENANCE


def test_staff_invite_verification_profile_completion_and_admin_approval_flow(
    client: TestClient,
) -> None:
    # Resident cannot invite staff
    forbidden_invite = client.post(
        "/api/admin/users/invite",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"email": "alex.guard@nestly.local", "role": "security"},
    )
    assert forbidden_invite.status_code == 403

    # Admin invites Security staff
    invite = client.post(
        "/api/admin/users/invite",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "email": "alex.guard@nestly.local",
            "role": "security",
            "display_name": "Alex Guard",
        },
    )
    assert invite.status_code == 201
    assert invite.json()["invited_role"] == "security"

    # Invited staff registers before verifying email -> pending & blocked from domain routes
    me_unverified = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-staff-invited-unverified"},
    )
    assert me_unverified.status_code == 200
    staff_data = me_unverified.json()
    assert staff_data["role"] == "security"
    assert staff_data["status"] == "pending"
    assert staff_data["email_verified"] is False
    assert staff_data["profile_completed"] is False

    blocked_visitors = client.get(
        "/api/visitors",
        headers={"Authorization": "Bearer token-staff-invited-unverified"},
    )
    assert blocked_visitors.status_code == 403
    assert blocked_visitors.json()["error_code"] == "ACCOUNT_NOT_ACTIVE"

    # Admin cannot approve before email verification
    too_early = client.patch(
        f"/api/admin/users/{staff_data['id']}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "active"},
    )
    assert too_early.status_code == 422
    assert too_early.json()["error_code"] == "EMAIL_VERIFICATION_REQUIRED"

    # Email verified, but profile still incomplete
    me_verified = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-staff-invited-verified"},
    )
    assert me_verified.status_code == 200
    assert me_verified.json()["email_verified"] is True
    assert me_verified.json()["profile_completed"] is False

    still_incomplete = client.patch(
        f"/api/admin/users/{staff_data['id']}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "active"},
    )
    assert still_incomplete.status_code == 422
    assert still_incomplete.json()["error_code"] == "PROFILE_COMPLETION_REQUIRED"

    # Staff completes profile
    completed = client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-staff-invited-verified"},
        json={"display_name": "Alex Guard", "phone": "+1-555-0202"},
    )
    assert completed.status_code == 200
    assert completed.json()["profile_completed"] is True
    assert completed.json()["status"] == "pending"

    # Admin approves -> account becomes active and security routes unlock
    approved = client.patch(
        f"/api/admin/users/{staff_data['id']}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "active", "reason": "Verified gate credentials"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"

    visitors_ok = client.get(
        "/api/visitors",
        headers={"Authorization": "Bearer token-staff-invited-verified"},
    )
    assert visitors_ok.status_code == 200


def test_maintenance_invite_activation_suspension_and_role_assignment(
    client: TestClient,
) -> None:
    # Admin invites Maintenance staff with skills
    invite = client.post(
        "/api/admin/users/invite",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "email": "sam.fix@nestly.local",
            "role": "maintenance",
            "display_name": "Sam Fix",
            "skills": ["electrical", "elevator"],
        },
    )
    assert invite.status_code == 201

    me = client.get(
        "/api/me",
        headers={"Authorization": "Bearer token-maint-invited-verified"},
    )
    assert me.status_code == 200
    maint_id = me.json()["id"]
    assert me.json()["role"] == "maintenance"
    assert me.json()["status"] == "pending"

    # Complete profile with skills
    client.patch(
        "/api/profile",
        headers={"Authorization": "Bearer token-maint-invited-verified"},
        json={
            "display_name": "Sam Fix",
            "phone": "+1-555-0303",
            "skills": ["electrical", "hvac"],
        },
    )

    # Inactive maintenance user does not appear as active technician yet
    techs_before = client.get(
        "/api/technicians",
        headers={"Authorization": "Bearer token-admin"},
    ).json()
    assert not any(t["profile_id"] == maint_id for t in techs_before)

    # Admin approves -> technician becomes active and work orders unlock
    approved = client.patch(
        f"/api/admin/users/{maint_id}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "active"},
    )
    assert approved.status_code == 200

    techs_after = client.get(
        "/api/technicians",
        headers={"Authorization": "Bearer token-admin"},
    ).json()
    assert any(t["profile_id"] == maint_id and t["active"] for t in techs_after)

    wo_ok = client.get(
        "/api/work-orders",
        headers={"Authorization": "Bearer token-maint-invited-verified"},
    )
    assert wo_ok.status_code == 200

    # Admin suspends -> work orders blocked and technician deactivated
    suspended = client.patch(
        f"/api/admin/users/{maint_id}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "suspended", "reason": "Shift audit"},
    )
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "suspended"

    wo_blocked = client.get(
        "/api/work-orders",
        headers={"Authorization": "Bearer token-maint-invited-verified"},
    )
    assert wo_blocked.status_code == 403
    assert wo_blocked.json()["error_code"] == "ACCOUNT_NOT_ACTIVE"

    # Admin cannot self-suspend or self-demote
    self_suspend = client.patch(
        f"/api/admin/users/{ADMIN_ID}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "suspended"},
    )
    assert self_suspend.status_code == 409

    self_demote = client.patch(
        f"/api/admin/users/{ADMIN_ID}/role",
        headers={"Authorization": "Bearer token-admin"},
        json={"role": "resident"},
    )
    assert self_demote.status_code == 409

    # Admin can reassign role & view directory
    reassigned = client.patch(
        f"/api/admin/users/{SECURITY_ID}/role",
        headers={"Authorization": "Bearer token-admin"},
        json={"role": "maintenance", "skills": ["plumbing"]},
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["role"] == "maintenance"

    directory = client.get(
        "/api/admin/users",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert directory.status_code == 200
    assert len(directory.json()["users"]) >= 6
    assert len(directory.json()["invitations"]) == 1

    # Admin can deactivate an account and revoke invitations
    deactivated = client.patch(
        f"/api/admin/users/{maint_id}/status",
        headers={"Authorization": "Bearer token-admin"},
        json={"status": "deactivated", "reason": "Left team"},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["status"] == "deactivated"

    extra_invite = client.post(
        "/api/admin/users/invite",
        headers={"Authorization": "Bearer token-admin"},
        json={"email": "temp.guard@nestly.local", "role": "security"},
    )
    assert extra_invite.status_code == 201
    revoked = client.delete(
        f"/api/admin/users/invitations/{extra_invite.json()['id']}",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
