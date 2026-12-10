import pytest

from contextlib import closing

from database import initialize_database, get_connection
from approvals import request_approval, decide_approval
from workflows import (
    execute_approved_action,
    get_workflow_executions
)


@pytest.fixture
def db(tmp_path):

    path = tmp_path / "test_governance.db"

    initialize_database(path)

    return path


def create_request(db):

    result = request_approval(
        "AGENT003",
        "employee.offboard",
        "EMP001",
        db
    )

    return result["approval_id"]


def approve(db, approval_id):

    return decide_approval(
        approval_id,
        "Approved",
        "DEMO-HUMAN-ADMIN",
        db
    )


def test_pending_approval_denied(db):

    approval_id = create_request(db)

    result = execute_approved_action(
        "AGENT003", approval_id, db
    )

    assert result["authorized"] is False


def test_approved_workflow_executes(db):

    approval_id = create_request(db)

    approve(db, approval_id)

    result = execute_approved_action(
        "AGENT003", approval_id, db
    )

    assert result["authorized"] is True
    assert result["status"] == "Executed"

    with closing(get_connection(db)) as conn:

        employee = conn.execute("""
            SELECT status FROM employees
            WHERE employee_id = 'EMP001'
        """).fetchone()

    assert employee["status"] == "Inactive"


def test_duplicate_execution_denied(db):

    approval_id = create_request(db)

    approve(db, approval_id)

    execute_approved_action(
        "AGENT003", approval_id, db
    )

    result = execute_approved_action(
        "AGENT003", approval_id, db
    )

    assert result["authorized"] is False

    assert len(get_workflow_executions(db)) == 1


def test_another_agent_cannot_execute(db):

    approval_id = create_request(db)

    approve(db, approval_id)

    result = execute_approved_action(
        "AGENT002", approval_id, db
    )

    assert result["authorized"] is False


def test_rejected_approval_cannot_execute(db):

    approval_id = create_request(db)

    decide_approval(
        approval_id,
        "Rejected",
        "DEMO-HUMAN-ADMIN",
        db
    )

    result = execute_approved_action(
        "AGENT003", approval_id, db
    )

    assert result["authorized"] is False


def test_revoked_permission_denied(db):

    approval_id = create_request(db)

    approve(db, approval_id)

    with closing(get_connection(db)) as conn:
        with conn:

            conn.execute("""
                DELETE FROM agent_permissions
                WHERE agent_id = 'AGENT003'
                AND permission = 'employee.offboard'
            """)

    result = execute_approved_action(
        "AGENT003", approval_id, db
    )

    assert result["authorized"] is False


def test_software_workflow(db):

    request = request_approval(
        "AGENT001",
        "software.request",
        "EMP001:Slack",
        db
    )

    approval_id = request["approval_id"]

    approve(db, approval_id)

    result = execute_approved_action(
        "AGENT001", approval_id, db
    )

    assert result["authorized"] is True


def test_travel_workflow(db):

    request = request_approval(
        "AGENT002",
        "travel.request",
        "EMP002:Mountain View",
        db
    )

    approval_id = request["approval_id"]

    approve(db, approval_id)

    result = execute_approved_action(
        "AGENT002", approval_id, db
    )

    assert result["authorized"] is True


def test_unknown_approval(db):

    result = execute_approved_action(
        "AGENT003", 99999, db
    )

    assert result["authorized"] is False