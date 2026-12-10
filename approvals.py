import argparse
import json

from contextlib import closing
from database import get_connection, DB_PATH
from governance import authorize
from audit import log_event


def request_approval(agent_id, action, resource, db_path=DB_PATH):

    supported_actions = {
        "employee.offboard",
        "employee.onboard",
        "software.request",
        "travel.request"
    }

    if action not in supported_actions:

        log_event(
            agent_id, action, resource,
            "DENIED: Unsupported action", db_path
        )

        return {
            "authorized": False,
            "reason": "Unsupported action"
        }

    access = authorize(agent_id, action, db_path)

    if not access["authorized"]:

        log_event(
            agent_id, action, resource,
            "DENIED: " + access["reason"], db_path
        )

        return access

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            existing = conn.execute("""
                SELECT id FROM approvals
                WHERE agent_id = ?
                AND action = ?
                AND resource = ?
                AND status = 'Pending'
            """, (agent_id, action, resource)).fetchone()

            if existing:

                return {
                    "authorized": True,
                    "approval_id": existing["id"],
                    "status": "Pending",
                    "message": "Approval already requested"
                }

            cursor = conn.execute("""
                INSERT INTO approvals
                (agent_id, action, resource, status)
                VALUES (?, ?, ?, 'Pending')
            """, (agent_id, action, resource))

            approval_id = cursor.lastrowid

            conn.execute("""
                INSERT INTO audit_logs
                (agent_id, action, resource, outcome)
                VALUES (?, ?, ?, ?)
            """, (
                agent_id,
                action,
                resource,
                "PENDING_APPROVAL"
            ))

    return {
        "authorized": True,
        "approval_id": approval_id,
        "status": "Pending",
        "message": "Human approval required"
    }


def get_approvals(db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:

        rows = conn.execute("""
            SELECT * FROM approvals
            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]


def decide_approval(
    approval_id,
    decision,
    approved_by,
    db_path=DB_PATH
):

    if decision not in {"Approved", "Rejected"}:

        return {
            "success": False,
            "reason": "Invalid decision"
        }

    # Demonstration administrator, not real authentication
    if approved_by != "DEMO-HUMAN-ADMIN":

        return {
            "success": False,
            "reason": "Unauthorized approver"
        }

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            approval = conn.execute("""
                SELECT * FROM approvals
                WHERE id = ?
            """, (approval_id,)).fetchone()

            if not approval:

                return {
                    "success": False,
                    "reason": "Approval not found"
                }

            if approval["status"] != "Pending":

                return {
                    "success": False,
                    "reason": "Approval already processed"
                }

            conn.execute("""
                UPDATE approvals
                SET status = ?, approved_by = ?
                WHERE id = ?
            """, (decision, approved_by, approval_id))

            conn.execute("""
                INSERT INTO audit_logs
                (agent_id, action, resource, outcome)
                VALUES (?, ?, ?, ?)
            """, (
                approved_by,
                approval["action"],
                approval["resource"],
                decision.upper()
            ))

    return {
        "success": True,
        "approval_id": approval_id,
        "status": decision,
        "approved_by": approved_by
    }


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "command",
        choices=["list", "approve", "reject"]
    )

    parser.add_argument(
        "approval_id",
        nargs="?",
        type=int
    )

    args = parser.parse_args()

    if args.command == "list":

        result = get_approvals()

    else:

        if args.approval_id is None:
            parser.error("Approval ID required")

        decision = (
            "Approved"
            if args.command == "approve"
            else "Rejected"
        )

        result = decide_approval(
            args.approval_id,
            decision,
            "DEMO-HUMAN-ADMIN"
        )

    print(json.dumps(result, indent=2))