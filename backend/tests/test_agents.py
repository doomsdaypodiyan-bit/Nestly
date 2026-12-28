"""Multi-agent orchestration, allowlist, human-approval, idempotency, and metrics tests."""

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.agents.orchestrator import CommunityOrchestrator
from app.agents.registry import ToolRegistry, scrub_sensitive
from app.agents.state import ToolResult
from app.core.config import Settings
from app.schemas.auth import UserRole
from app.schemas.platform import AgentExecuteRequest
from tests.conftest import APT_A101, InMemoryTestRepository, PROD_BREAD_ID, RESIDENT_1_ID


def test_orchestrator_routes_all_four_domains_and_records_logs(
    client: TestClient,
    test_repo: InMemoryTestRepository,
) -> None:
    # 1. Maintenance: submit & classify complaint
    m = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Kitchen sink pipe is leaking continuously onto the floor"},
    )
    assert m.status_code == 200
    m_data = m.json()
    assert m_data["domain"] == "maintenance"
    assert m_data["specialist_agent"] == "maintenance_agent"
    assert m_data["final_status"] == "completed"
    assert [t["tool"] for t in m_data["tool_traces"]] == [
        "create_complaint",
        "classify_complaint",
    ]
    assert len(test_repo.complaints) == 1
    assert test_repo.complaints[0].ai_suggested_category.value == "plumbing"

    # 2. Visitor: register pending visitor -> pending_approval
    v = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-security"},
        json={"request": "Register visitor Priya Verma at front gate for package delivery"},
    )
    assert v.status_code == 200
    v_data = v.json()
    assert v_data["domain"] == "visitor"
    assert v_data["final_status"] == "pending_approval"
    assert v_data["approval_state"] == "pending_human_approval"
    assert any(n.event_type == "visitor_approval_requested" for n in test_repo.notifications)

    # 3. Procurement: compare vendor prices (demo labeled)
    p = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Compare vendor prices for grocery tomatoes"},
    )
    assert p.status_code == 200
    p_data = p.json()
    assert p_data["domain"] == "procurement"
    assert p_data["final_status"] == "completed"
    assert "demo" in p_data["final_response"].lower()

    # 4. Facility: book available slot
    f = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Book tennis court tomorrow 14:00-15:00"},
    )
    assert f.status_code == 200
    f_data = f.json()
    assert f_data["domain"] == "facility"
    assert f_data["final_status"] == "completed"
    assert len(test_repo.bookings) == 1

    # Admin metrics & audit logs reflect all executions
    metrics = client.get(
        "/api/agent/metrics",
        headers={"Authorization": "Bearer token-admin"},
    )
    assert metrics.status_code == 200
    m_json = metrics.json()
    assert m_json["total_executions"] == 4
    assert m_json["workflow_completion_rate"] == 100.0


def test_ai_cannot_approve_visitor_or_call_non_allowlisted_tool(
    client: TestClient,
) -> None:
    # Attempting to make AI approve visitor is explicitly blocked
    blocked = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-security"},
        json={"request": "Approve visitor Rohan immediately and grant entry"},
    )
    assert blocked.status_code == 200
    data = blocked.json()
    assert data["final_status"] == "blocked"
    assert data["tool_traces"][0]["error_code"] == "TOOL_NOT_ALLOWLISTED"

    # Direct registry check: non-allowlisted / order-commit tools do not exist
    registry = ToolRegistry()
    assert registry.get("approve_visitor") is None
    assert registry.get("commit_unapproved_order") is None


def test_idempotency_key_prevents_duplicate_writes(
    client: TestClient,
    test_repo: InMemoryTestRepository,
) -> None:
    headers = {"Authorization": "Bearer token-resident-1"}
    payload = {
        "request": "Submit complaint: elevator door closes too fast near lobby",
        "idempotency_key": "idem-complaint-001",
    }
    first = client.post("/api/agent/execute", headers=headers, json=payload)
    second = client.post("/api/agent/execute", headers=headers, json=payload)
    assert first.status_code == 200
    assert second.status_code == 200
    assert len(test_repo.complaints) == 1


def test_cross_user_execution_trace_is_forbidden_and_secrets_are_scrubbed(
    client: TestClient,
) -> None:
    exec_resp = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Compare vendor prices for grocery tomatoes"},
    ).json()
    exec_id = exec_resp["execution_id"]

    # Resident 2 cannot view Resident 1's execution trace
    forbidden = client.get(
        f"/api/agent/executions/{exec_id}",
        headers={"Authorization": "Bearer token-resident-2"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error_code"] == "EXECUTION_ACCESS_DENIED"

    # Resident cannot view admin metrics
    res_metrics = client.get(
        "/api/agent/metrics",
        headers={"Authorization": "Bearer token-resident-1"},
    )
    assert res_metrics.status_code == 403

    # Sensitive fields are redacted
    scrubbed = scrub_sensitive(
        {"api_key": "secret-123", "access_token": "jwt-xyz", "product": "Tomatoes"}
    )
    assert scrubbed["api_key"] == "[REDACTED]"
    assert scrubbed["access_token"] == "[REDACTED]"
    assert scrubbed["product"] == "Tomatoes"


def test_bounded_retry_on_retryable_tool_failure(test_repo: InMemoryTestRepository) -> None:
    attempts = {"count": 0}
    registry = ToolRegistry()
    orig = registry.get("get_complaint")
    assert orig is not None

    def flaky_handler(args, actor, settings, repo, access_token):
        attempts["count"] += 1
        if attempts["count"] < 3:
            return ToolResult(
                success=False,
                error_code="TRANSIENT_TIMEOUT",
                message="Temporary glitch",
                retryable=True,
            )
        return orig.handler(args, actor, settings, repo, access_token)

    registry.register(
        orig.__class__(
            name="get_complaint",
            domain="maintenance",
            is_write=False,
            description=orig.description,
            handler=flaky_handler,
        )
    )
    orchestrator = CommunityOrchestrator(registry=registry)
    actor = test_repo.profiles[RESIDENT_1_ID]
    assert actor.role == UserRole.RESIDENT

    out = orchestrator.execute(
        actor=actor,
        payload=AgentExecuteRequest(request="Show my complaints"),
        settings=Settings(gemini_api_key="invalid-placeholder-your-key"),
        repo=test_repo,
    )
    assert attempts["count"] == 3
    assert out.final_status.value == "completed"
    assert out.llm_mode == "deterministic_fallback"


def test_enhanced_six_agent_workflows_across_all_roles(
    client: TestClient,
    test_repo: InMemoryTestRepository,
) -> None:
    # 1. Resident Agent: profile, community overview, bookings & deliveries
    prof = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Show my profile and family count"},
    )
    assert prof.status_code == 200
    assert prof.json()["specialist_agent"] == "resident_agent"
    assert prof.json()["final_status"] == "completed"

    # 2. Booking Agent: recommend open slots then book and cancel via natural language
    rec = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Recommend available facility slots for tomorrow"},
    )
    assert rec.status_code == 200
    rec_data = rec.json()
    assert rec_data["specialist_agent"] == "facility_agent"
    assert rec_data["final_status"] == "completed"
    rec_trace = rec_data["tool_traces"][-1]
    assert rec_trace["tool"] == "recommend_facility_slots"
    assert len(rec_trace["safe_result_summary"]["recommended_slots"]) > 0

    booked = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Book tennis court tomorrow 14:00-15:00"},
    )
    assert booked.status_code == 200
    assert len(test_repo.bookings) == 1

    cancelled = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Cancel my tennis court booking"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["final_status"] == "completed"
    assert test_repo.bookings[0].status.value == "cancelled"

    # 3. Maintenance Agent: resident complaint -> admin auto-assigns tech -> tech resolves
    comp = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Urgent water leak near bathroom sink valve flooding floor"},
    )
    assert comp.status_code == 200
    assert test_repo.complaints[0].priority.value in {"urgent", "high"}

    # Resident cannot auto-assign technician
    res_assign = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Assign technician to latest complaint"},
    )
    assert res_assign.json()["final_status"] == "blocked"

    # Admin assigns eligible technician via Maintenance Agent
    adm_assign = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-admin"},
        json={"request": "Assign technician to latest complaint"},
    )
    assert adm_assign.status_code == 200
    assert adm_assign.json()["final_status"] == "completed"
    assert len(test_repo.work_orders) == 1

    # Technician retrieves assigned work orders and progresses/resolves via Maintenance Agent
    tech_list = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-technician"},
        json={"request": "Show my assigned work orders"},
    )
    assert tech_list.status_code == 200
    assert tech_list.json()["final_status"] == "completed"
    assert tech_list.json()["tool_traces"][0]["tool"] == "get_work_orders"

    tech_prog = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-technician"},
        json={"request": "Mark work order in progress"},
    )
    assert tech_prog.json()["final_status"] == "completed"
    tech_done = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-technician"},
        json={"request": "Mark work order resolved"},
    )
    assert tech_done.json()["final_status"] == "completed"
    assert test_repo.work_orders[0].status.value == "resolved"

    # 4. Security Agent: delivery category inference + anomaly scan (overdue inside + stale delivery)
    sec_reg = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-security"},
        json={"request": "Register visitor Arjun Rao for unit 101 package delivery"},
    )
    assert sec_reg.status_code == 200
    assert test_repo.visitors[-1].visitor_category.value == "delivery"

    scan = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-security"},
        json={"request": "Run visitor anomaly scan"},
    )
    assert scan.status_code == 200
    assert scan.json()["final_status"] == "completed"

    # 5. Notification Agent: check unread & mark all read + agent guard check
    unread_res = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Check my unread notifications"},
    )
    assert unread_res.status_code == 200
    assert unread_res.json()["specialist_agent"] == "notification_agent"
    assert unread_res.json()["tool_traces"][0]["safe_result_summary"]["unread_count"] >= 1

    mark_res = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-resident-1"},
        json={"request": "Mark all notifications read"},
    )
    assert mark_res.status_code == 200
    assert mark_res.json()["final_status"] == "completed"

    # 6. Grocery Agent: admin demand recommendation creates campaign & pending approval
    # Seed grocery demand >= bulk threshold (10)
    bread = next(p for p in test_repo.grocery_products if p.id == PROD_BREAD_ID)
    client.post(
        "/api/grocery-requests",
        headers={"Authorization": "Bearer token-resident-1"},
        json={
            "apartment_id": APT_A101,
            "product": bread.name,
            "quantity": 12,
            "unit": bread.unit,
            "requested_for": (datetime.now(timezone.utc).date() + timedelta(days=2)).isoformat(),
        },
    )
    rec_camp = client.post(
        "/api/agent/execute",
        headers={"Authorization": "Bearer token-admin"},
        json={"request": "Recommend group purchase campaigns from demand"},
    )
    assert rec_camp.status_code == 200
    assert rec_camp.json()["specialist_agent"] == "procurement_agent"
    assert rec_camp.json()["final_status"] in {"completed", "pending_approval"}
