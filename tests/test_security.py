import pytest

from contextlib import closing

from database import initialize_database, get_connection
from audit import get_audit_logs

from security import (
    security_inspection,
    conduct_access_review,
    generate_soc2_evidence
)


@pytest.fixture
def db(tmp_path):

    path = tmp_path / "security_test.db"
    initialize_database(path)

    return path


def test_security_agent_authorized(db):

    result = security_inspection("AGENT004", db)

    assert result["authorized"] is True


def test_finance_agent_denied(db):

    result = security_inspection("AGENT002", db)

    assert result["authorized"] is False
    assert "findings" not in result


def test_missing_mfa_detected(db):

    result = security_inspection("AGENT004", db)

    assert any(
        finding["category"] == "Missing MFA"
        and finding["resource"] == "EMP002"
        for finding in result["findings"]
    )


def test_inactive_agent_permission_detected(db):

    result = security_inspection("AGENT004", db)

    assert any(
        finding["resource"] == "AGENT005"
        for finding in result["findings"]
    )


def test_mfa_remediation(db):

    with closing(get_connection(db)) as conn:
        with conn:

            conn.execute("""
                UPDATE employees
                SET mfa_enabled = 1
                WHERE employee_id = 'EMP002'
            """)

    result = security_inspection("AGENT004", db)

    assert result["high_risk"] == 0


def test_access_review_authorized(db):

    result = conduct_access_review("AGENT004", db)

    assert result["authorized"] is True
    assert result["review_status"] == "Pending Human Review"


def test_access_review_denied(db):

    result = conduct_access_review("AGENT001", db)

    assert result["authorized"] is False
    assert "review_items" not in result


def test_access_review_revoke_recommendation(db):

    result = conduct_access_review("AGENT004", db)

    assert any(
        item["agent_id"] == "AGENT005"
        and item["recommendation"] == "REVOKE"
        for item in result["review_items"]
    )


def test_soc2_evidence_generated(db):

    result = generate_soc2_evidence("AGENT004", db)

    assert result["authorized"] is True
    assert "controls" in result
    assert result["environment"] == "Simulated Enterprise"


def test_soc2_evidence_denied(db):

    result = generate_soc2_evidence("AGENT002", db)

    assert result["authorized"] is False
    assert "controls" not in result


def test_security_activity_audited(db):

    security_inspection("AGENT004", db)
    security_inspection("AGENT002", db)

    logs = get_audit_logs(db)

    assert any(
        log["outcome"] == "SUCCESS"
        for log in logs
    )

    assert any(
        log["outcome"].startswith("DENIED")
        for log in logs
    )


def test_disabled_agent_denied(db):

    result = security_inspection("AGENT005", db)

    assert result["authorized"] is False


def test_unknown_agent_denied(db):

    result = security_inspection("UNKNOWN", db)

    assert result["authorized"] is False