"""Authentication and profile resolution service."""

from fastapi import status

from app.core.security import ApiError, AuthenticatedIdentity
from app.database.repository import DataRepository
from app.schemas.auth import (
    AccountStatus,
    AdminApartmentAssignRequest,
    AdminUserDirectoryResponse,
    AdminUserRoleUpdate,
    AdminUserStatusUpdate,
    ApartmentRecord,
    CurrentUserResponse,
    ProfileUpdate,
    ResidentApartmentLinkRequest,
    StaffInviteCreate,
    StaffInviteResponse,
    UserRole,
)
from app.services.common import require_roles


def resolve_current_user(
    identity: AuthenticatedIdentity,
    repo: DataRepository,
) -> CurrentUserResponse:
    """Load or safely provision the authoritative server-side user profile and apartments."""
    profile = repo.get_user_profile(
        user_id=identity.user_id,
        email=identity.email,
        access_token=identity.access_token,
        email_verified=identity.email_verified,
    )
    if profile is None:
        profile = repo.ensure_resident_profile(
            user_id=identity.user_id,
            email=identity.email,
            display_name=identity.display_name,
            avatar_url=identity.avatar_url,
            access_token=identity.access_token,
            email_verified=identity.email_verified,
        )
    if profile is None:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user does not have a provisioned Nestly profile.",
            error_code="PROFILE_NOT_FOUND",
        )
    return profile


def update_own_profile(
    actor: CurrentUserResponse,
    payload: ProfileUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Update allowed profile fields (display_name, phone, avatar_url, skills) for the signed-in user."""
    if actor.status in (
        AccountStatus.REJECTED,
        AccountStatus.SUSPENDED,
        AccountStatus.DEACTIVATED,
    ):
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot update profile while account status is '{actor.status.value}'.",
            error_code="ACCOUNT_NOT_ACTIVE",
        )

    was_ready = actor.email_verified and actor.profile_completed
    updated = repo.update_user_profile(
        user_id=actor.id,
        email=actor.email,
        display_name=payload.display_name,
        phone=payload.phone,
        avatar_url=payload.avatar_url,
        skills=payload.skills,
        access_token=access_token,
    )
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )

    if (
        updated.status == AccountStatus.PENDING
        and updated.email_verified
        and updated.profile_completed
        and not was_ready
    ):
        try:
            for admin_id in repo.list_admin_ids(access_token):
                repo.create_notification(
                    recipient_id=admin_id,
                    title="Staff onboarding ready for approval",
                    body=(
                        f"{updated.display_name} ({updated.email or updated.id}) verified email "
                        f"and completed profile for '{updated.role.value}' role."
                    ),
                    event_type="staff_pending_approval",
                    deep_link="ai_control",
                    dedupe_key=f"staff-ready-{updated.id}",
                    access_token=access_token,
                )
        except Exception:
            pass

    return updated


def list_permitted_apartments(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[ApartmentRecord]:
    """Return all apartments for admin/security or active memberships for residents."""
    if actor.role in (UserRole.ADMIN, UserRole.SECURITY):
        return repo.list_apartments(resident_id=None, access_token=access_token)
    if actor.role == UserRole.RESIDENT:
        return repo.list_apartments(resident_id=actor.id, access_token=access_token)
    return []


def list_available_apartments(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[ApartmentRecord]:
    """Return unassigned apartment units available for onboarding."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Only residents and admins can view available apartments.",
    )
    return repo.list_available_apartments(access_token=access_token)


def link_own_apartment(
    actor: CurrentUserResponse,
    payload: ResidentApartmentLinkRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Allow an unlinked resident to claim an unassigned apartment unit."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only resident accounts can link a residential unit.",
    )
    if actor.apartments:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your account already has an active apartment linked. Contact an admin to modify unit assignments.",
            error_code="APARTMENT_ALREADY_LINKED",
        )
    return repo.link_resident_apartment(
        user_id=actor.id,
        email=actor.email,
        apartment_id=payload.apartment_id,
        relationship=payload.relationship.value,
        require_unassigned=True,
        access_token=access_token,
    )


def list_residents(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> list[CurrentUserResponse]:
    """List resident profiles and their linked units (admin only)."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only community admins can list resident accounts.",
    )
    return repo.list_residents(access_token=access_token)


def admin_assign_apartment(
    actor: CurrentUserResponse,
    payload: AdminApartmentAssignRequest,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Allow a community admin to assign any apartment unit to a resident."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only community admins can assign apartments to other users.",
    )
    target = repo.get_user_profile(
        user_id=payload.resident_id,
        email=None,
        access_token=access_token,
    )
    if target is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target resident profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )
    return repo.link_resident_apartment(
        user_id=target.id,
        email=target.email,
        apartment_id=payload.apartment_id,
        relationship=payload.relationship.value,
        require_unassigned=False,
        access_token=access_token,
    )


def list_admin_user_directory(
    actor: CurrentUserResponse,
    repo: DataRepository,
    access_token: str | None = None,
) -> AdminUserDirectoryResponse:
    """Return all users and staff invitations for Admin User Management."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can access user management.",
    )
    return AdminUserDirectoryResponse(
        users=repo.list_all_users(access_token=access_token),
        invitations=repo.list_staff_invitations(access_token=access_token),
    )


def invite_staff_member(
    actor: CurrentUserResponse,
    payload: StaffInviteCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> StaffInviteResponse:
    """Invite Security or Maintenance staff via Supabase Auth + staff_invitations."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can invite Security or Maintenance staff.",
    )
    target_role = UserRole(payload.role.value)
    return repo.create_staff_invitation(
        email=str(payload.email),
        role=target_role,
        invited_by=actor.id,
        display_name=payload.display_name,
        skills=payload.skills,
        redirect_url=payload.redirect_url,
        access_token=access_token,
    )


def revoke_staff_invitation(
    actor: CurrentUserResponse,
    invitation_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> dict[str, str]:
    """Revoke an outstanding staff invitation."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can revoke staff invitations.",
    )
    revoked = repo.revoke_staff_invitation(invitation_id, access_token=access_token)
    if not revoked:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff invitation not found.",
            error_code="INVITATION_NOT_FOUND",
        )
    return {"status": "revoked", "id": invitation_id}


def update_user_status(
    actor: CurrentUserResponse,
    target_user_id: str,
    payload: AdminUserStatusUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Approve, reject, suspend, reactivate, or deactivate a user account."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can manage account activation statuses.",
    )
    if target_user_id == actor.id and payload.status != AccountStatus.ACTIVE:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot suspend, reject, or deactivate your own administrator account.",
            error_code="SELF_STATUS_LOCKED",
        )

    target = repo.get_user_profile(target_user_id, None, access_token)
    if target is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )

    if (
        payload.status == AccountStatus.ACTIVE
        and target.role in (UserRole.SECURITY, UserRole.MAINTENANCE)
    ):
        if not target.email_verified:
            raise ApiError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Staff member must verify their email address before activation.",
                error_code="EMAIL_VERIFICATION_REQUIRED",
            )
        if not target.profile_completed:
            raise ApiError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Staff member must complete their profile (name and phone) before activation.",
                error_code="PROFILE_COMPLETION_REQUIRED",
            )

    updated = repo.update_user_status(
        user_id=target_user_id,
        new_status=payload.status,
        reason=payload.reason,
        reviewed_by=actor.id,
        access_token=access_token,
    )
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )

    try:
        repo.create_notification(
            recipient_id=updated.id,
            title=f"Account status updated: {updated.status.value}",
            body=(
                f"Your Nestly {updated.role.value} account is now '{updated.status.value}'."
                + (f" Note: {payload.reason.strip()}" if payload.reason and payload.reason.strip() else "")
            ),
            event_type="account_status_changed",
            deep_link="profile",
            access_token=access_token,
        )
    except Exception:
        pass

    return updated


def update_user_role(
    actor: CurrentUserResponse,
    target_user_id: str,
    payload: AdminUserRoleUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> CurrentUserResponse:
    """Assign or update a user's community role (admin only)."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can assign user roles.",
    )
    if target_user_id == actor.id and payload.role != UserRole.ADMIN:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot remove your own administrator role.",
            error_code="SELF_ROLE_LOCKED",
        )
    updated = repo.update_user_role(
        user_id=target_user_id,
        new_role=payload.role,
        skills=payload.skills,
        reviewed_by=actor.id,
        access_token=access_token,
    )
    if updated is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
            error_code="PROFILE_NOT_FOUND",
        )
    return updated
