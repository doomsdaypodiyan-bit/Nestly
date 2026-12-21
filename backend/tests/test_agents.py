"""Multi-agent orchestration, allowlist, human-approval, idempotency, and metrics tests."""

from fastapi.testclient import TestClient

from app.agents.orchestrator import CommunityOrchestrator
from app.agents.registry import ToolRegistry, scrub_sensitive
from app.agents.state import ToolResult
from app.core.config import Settings
from app.schemas.auth import UserRole
from app.schemas.platform import AgentExecuteRequest
from tests.conftest import InMemoryTestRepository, RESIDENT_1_ID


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
