"""Complaint business rules, AI classification suggestions, and resolution confirmation."""

import json
from fastapi import status

from app.core.config import Settings
from app.core.security import ApiError
from app.database.repository import DataRepository
from app.schemas.auth import CurrentUserResponse, UserRole
from app.schemas.complaint import (
    ComplaintCategory,
    ComplaintClassificationResponse,
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintPriority,
    ComplaintResponse,
    ComplaintStatus,
    ComplaintUpdate,
)
from app.schemas.platform import WorkflowTriggerEvent
from app.services.common import require_roles, resolve_resident_apartment
from app.services.workflow_service import dispatch_domain_event
from app.services.notification_service import send_safe_notification


def submit_complaint(
    actor: CurrentUserResponse,
    payload: ComplaintCreate,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Create a complaint with server-derived resident identity and apartment verification."""
    require_roles(
        actor,
        {UserRole.RESIDENT},
        "Only residents can submit resident complaints.",
    )
    apartment_id = resolve_resident_apartment(
        actor=actor,
        requested_apartment_id=str(payload.apartment_id) if payload.apartment_id else None,
        repo=repo,
        access_token=access_token,
    )
    created = repo.create_complaint(
        resident_id=actor.id,
        apartment_id=apartment_id,
        category=payload.category,
        description=payload.description,
        priority=payload.priority,
        image_urls=payload.image_urls,
        access_token=access_token,
    )
    dispatch_domain_event(
        actor=actor,
        trigger_event=WorkflowTriggerEvent.COMPLAINT_SUBMITTED,
        entity_type="complaint",
        entity_id=created.id,
        repo=repo,
        context={
            "category": created.category.value,
            "priority": created.priority.value,
            "notify_recipient_id": actor.id,
            "notify_title": "Maintenance Complaint Logged",
            "notify_body": f"Your {created.category.value} request has been queued for triage.",
        },
        access_token=access_token,
    )
    return created


def list_permitted_complaints(
    actor: CurrentUserResponse,
    repo: DataRepository,
    complaint_status: ComplaintStatus | None = None,
    category: ComplaintCategory | None = None,
    limit: int = 20,
    offset: int = 0,
    access_token: str | None = None,
) -> ComplaintListResponse:
    """Return complaints scoped to the authenticated actor's role."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role does not have permission to view resident complaints.",
    )
    scoped_resident_id = actor.id if actor.role == UserRole.RESIDENT else None
    items, total = repo.list_complaints(
        resident_id=scoped_resident_id,
        complaint_status=complaint_status,
        category=category,
        limit=limit,
        offset=offset,
        access_token=access_token,
    )
    return ComplaintListResponse(items=items, total=total, limit=limit, offset=offset)


def get_permitted_complaint(
    actor: CurrentUserResponse,
    complaint_id: str,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Fetch a single complaint only if the actor is authorized to view it."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Your role does not have permission to view complaints.",
    )
    complaint = repo.get_complaint_by_id(complaint_id, access_token)
    if complaint is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
            error_code="COMPLAINT_NOT_FOUND",
        )
    if actor.role == UserRole.RESIDENT and complaint.resident_id != actor.id:
        raise ApiError(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access another resident's complaint.",
            error_code="COMPLAINT_ACCESS_DENIED",
        )
    return complaint


def update_complaint_admin(
    actor: CurrentUserResponse,
    complaint_id: str,
    payload: ComplaintUpdate,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Allow admins to update complaint operational status or priority."""
    require_roles(
        actor,
        {UserRole.ADMIN},
        "Only administrators can update complaint operational status.",
    )
    existing = repo.get_complaint_by_id(complaint_id, access_token)
    if existing is None:
        raise ApiError(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
            error_code="COMPLAINT_NOT_FOUND",
        )
    updated = repo.update_complaint(
        complaint_id=complaint_id,
        complaint_status=payload.status,
        priority=payload.priority,
        access_token=access_token,
    )
    return updated or existing


def _heuristic_classify(description: str, fallback_category: ComplaintCategory) -> tuple[ComplaintCategory, ComplaintPriority, float, str]:
    text = description.lower()
    cat = fallback_category
    if any(w in text for w in ("pipe", "leak", "water", "sink", "drain", "faucet", "toilet")):
        cat = ComplaintCategory.PLUMBING
    elif any(w in text for w in ("light", "power", "wire", "socket", "breaker", "spark", "electric")):
        cat = ComplaintCategory.ELECTRICAL
    elif any(w in text for w in ("ac", "air", "heat", "hvac", "cooling", "vent", "thermostat")):
        cat = ComplaintCategory.HVAC
    elif any(w in text for w in ("lift", "elevator")):
        cat = ComplaintCategory.ELEVATOR
    elif any(w in text for w in ("gate", "camera", "intercom", "lock", "guard")):
        cat = ComplaintCategory.SECURITY
    elif any(w in text for w in ("trash", "clean", "dirty", "odor", "garbage", "spill")):
        cat = ComplaintCategory.CLEANING

    if any(w in text for w in ("fire", "spark", "smoke", "flood", "gas", "stuck in elevator", "emergency", "shock")):
        return cat, ComplaintPriority.URGENT, 0.88, "Safety-critical keywords detected; flagged for immediate human review."
    if any(w in text for w in ("broken", "leaking", "continuously", "not working", "no power", "no water")):
        return cat, ComplaintPriority.HIGH, 0.82, "Active service disruption indicated in complaint text."
    if any(w in text for w in ("slow", "minor", "flicker", "noise", "squeak")):
        return cat, ComplaintPriority.MEDIUM, 0.76, "Standard maintenance issue without immediate safety indicators."
    return cat, ComplaintPriority.LOW, 0.68, "General maintenance request; human review recommended."


def classify_complaint_advisory(
    actor: CurrentUserResponse,
    complaint_id: str,
    settings: Settings,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintClassificationResponse:
    """Suggest category & urgency (advisory only; never sets operational status)."""
    complaint = get_permitted_complaint(actor, complaint_id, repo, access_token)

    cat, prio, conf, reason = _heuristic_classify(complaint.description, complaint.category)
    source = "deterministic_fallback"

    api_key = settings.gemini_api_key.strip()
    if api_key and "your-" not in api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            prompt = (
                "Classify this residential maintenance complaint into JSON with keys "
                "'category' (one of plumbing, electrical, hvac, cleaning, security, elevator, common_area, other), "
                "'priority' (one of low, medium, high, urgent), 'confidence' (0..1 float), and 'reason' (short string). "
                f"Complaint text: {complaint.description}"
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            parsed = json.loads(resp.text or "{}")
            cat = ComplaintCategory(parsed.get("category", cat.value))
            prio = ComplaintPriority(parsed.get("priority", prio.value))
            conf = max(0.0, min(1.0, float(parsed.get("confidence", conf))))
            reason = str(parsed.get("reason") or reason)[:300]
            source = "gemini"
        except Exception:
            source = "deterministic_fallback"

    repo.save_complaint_ai_suggestion(
        complaint_id=complaint_id,
        suggested_category=cat,
        suggested_priority=prio,
        confidence=conf,
        reason=reason,
        access_token=access_token,
    )
    repo.record_audit_log(
        actor_id=actor.id,
        action="complaint_ai_classified",
        entity_type="complaint",
        entity_id=complaint_id,
        metadata={"suggested_category": cat.value, "suggested_priority": prio.value, "source": source},
        access_token=access_token,
    )

    return ComplaintClassificationResponse(
        complaint_id=complaint_id,
        suggested_category=cat,
        suggested_priority=prio,
        confidence=conf,
        reason=reason,
        requires_human_review=(prio == ComplaintPriority.URGENT or conf < 0.7),
        source=source,
    )


def confirm_complaint_resolution(
    actor: CurrentUserResponse,
    complaint_id: str,
    note: str | None,
    repo: DataRepository,
    access_token: str | None = None,
) -> ComplaintResponse:
    """Allow owning resident or admin to confirm resolution and close the complaint."""
    require_roles(
        actor,
        {UserRole.RESIDENT, UserRole.ADMIN},
        "Only the owning resident or an admin can confirm complaint resolution.",
    )
    complaint = get_permitted_complaint(actor, complaint_id, repo, access_token)
    if complaint.status != ComplaintStatus.RESOLVED:
        raise ApiError(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Complaint must be 'resolved' before confirmation (current: '{complaint.status.value}').",
            error_code="INVALID_STATE_TRANSITION",
        )
    updated = repo.confirm_complaint_resolution(complaint_id, actor.id, access_token)
    repo.record_audit_log(
        actor_id=actor.id,
        action="complaint_resolution_confirmed",
        entity_type="complaint",
        entity_id=complaint_id,
        metadata={"note": note or ""},
        access_token=access_token,
    )
    send_safe_notification(
        repo=repo,
        recipient_id=complaint.resident_id,
        event_type="complaint_closed",
        title="Complaint resolution confirmed",
        body=f"Complaint {complaint_id[:8]} has been confirmed and closed.",
        access_token=access_token,
    )
    return updated or complaint
