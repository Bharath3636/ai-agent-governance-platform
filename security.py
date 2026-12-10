import json

from datetime import datetime, timezone
from contextlib import closing

from database import get_connection, DB_PATH
from governance import authorize
from audit import log_event


def security_inspection(agent_id, db_path=DB_PATH):

    access = authorize(agent_id, "security.inspect", db_path)

    if not access["authorized"]:
        log_event(
            agent_id, "security.inspect", "Security Dashboard",
            "DENIED: " + access["reason"], db_path
        )
        return access

    with closing(get_connection(db_path)) as conn:

        missing_mfa = conn.execute("""
            SELECT employee_id, name, department
            FROM employees
            WHERE status = 'Active'
            AND mfa_enabled = 0
        """).fetchall()

        inactive_agents = conn.execute("""
            SELECT a.agent_id, a.name, p.permission
            FROM agents a
            JOIN agent_permissions p
                ON a.agent_id = p.agent_id
            WHERE a.status != 'Active'
        """).fetchall()

        inactive_employees = conn.execute("""
            SELECT employee_id, name, department
            FROM employees
            WHERE status != 'Active'
        """).fetchall()

    findings = []

    for row in missing_mfa:
        findings.append({
            "severity": "High",
            "category": "Missing MFA",
            "resource": row["employee_id"],
            "description": f"{row['name']} has no MFA enabled"
        })

    for row in inactive_agents:
        findings.append({
            "severity": "Medium",
            "category": "Retained Agent Permission",
            "resource": row["agent_id"],
            "description": (
                f"Inactive agent retains {row['permission']}"
            )
        })

    log_event(
        agent_id, "security.inspect",
        "Security Dashboard", "SUCCESS", db_path
    )

    return {
        "authorized": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_findings": len(findings),
        "high_risk": sum(
            f["severity"] == "High" for f in findings
        ),
        "medium_risk": sum(
            f["severity"] == "Medium" for f in findings
        ),
        "findings": findings,
        "inactive_employees_for_review": [
            dict(row) for row in inactive_employees
        ]
    }


def conduct_access_review(agent_id, db_path=DB_PATH):

    access = authorize(agent_id, "access.review", db_path)

    if not access["authorized"]:
        log_event(
            agent_id, "access.review", "Agent Permissions",
            "DENIED: " + access["reason"], db_path
        )
        return access

    with closing(get_connection(db_path)) as conn:

        rows = conn.execute("""
            SELECT
                a.agent_id,
                a.name,
                a.department,
                a.status,
                p.permission
            FROM agents a
            LEFT JOIN agent_permissions p
                ON a.agent_id = p.agent_id
            ORDER BY a.agent_id, p.permission
        """).fetchall()

    review_items = []

    for row in rows:

        item = dict(row)

        if item["status"] != "Active" and item["permission"]:
            item["recommendation"] = "REVOKE"
        elif item["permission"] is None:
            item["recommendation"] = "NO_PERMISSION_ASSIGNED"
        else:
            item["recommendation"] = "VERIFY_BUSINESS_NEED"

        review_items.append(item)

    now = datetime.now(timezone.utc)

    quarter = ((now.month - 1) // 3) + 1

    log_event(
        agent_id, "access.review",
        "Agent Permissions", "SUCCESS", db_path
    )

    return {
        "authorized": True,
        "review_period": f"{now.year}-Q{quarter}",
        "review_status": "Pending Human Review",
        "total_items": len(review_items),
        "revocation_candidates": sum(
            item["recommendation"] == "REVOKE"
            for item in review_items
        ),
        "review_items": review_items
    }


def generate_soc2_evidence(agent_id, db_path=DB_PATH):

    access = authorize(agent_id, "access.review", db_path)

    if not access["authorized"]:
        log_event(
            agent_id, "access.review", "SOC2 Evidence",
            "DENIED: " + access["reason"], db_path
        )
        return access

    with closing(get_connection(db_path)) as conn:

        employees = conn.execute("""
            SELECT COUNT(*) FROM employees
        """).fetchone()[0]

        agents = conn.execute("""
            SELECT COUNT(*) FROM agents
        """).fetchone()[0]

        missing_mfa = conn.execute("""
            SELECT COUNT(*) FROM employees
            WHERE status = 'Active'
            AND mfa_enabled = 0
        """).fetchone()[0]

        audit_events = conn.execute("""
            SELECT COUNT(*) FROM audit_logs
        """).fetchone()[0]

        denied_events = conn.execute("""
            SELECT COUNT(*) FROM audit_logs
            WHERE outcome LIKE 'DENIED:%'
        """).fetchone()[0]

        approval_summary = conn.execute("""
            SELECT status, COUNT(*) AS total
            FROM approvals
            GROUP BY status
        """).fetchall()

        inactive_permissions = conn.execute("""
            SELECT COUNT(*)
            FROM agents a
            JOIN agent_permissions p
                ON a.agent_id = p.agent_id
            WHERE a.status != 'Active'
        """).fetchone()[0]

    evidence = {
        "authorized": True,
        "report_type": "SOC 2 Readiness Evidence",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generated_by": agent_id,
        "environment": "Simulated Enterprise",
        "controls": {
            "identity_inventory": {
                "employees": employees,
                "registered_agents": agents
            },
            "logical_access_security": {
                "missing_mfa": missing_mfa,
                "inactive_agent_permissions": inactive_permissions
            },
            "security_monitoring": {
                "audit_events": audit_events,
                "denied_access_events": denied_events
            },
            "approval_controls": {
                row["status"]: row["total"]
                for row in approval_summary
            }
        },
        "disclaimer": (
            "Demonstration evidence only. "
            "Not a formal SOC 2 audit or certification."
        )
    }

    log_event(
        agent_id, "access.review",
        "SOC2 Evidence", "SUCCESS", db_path
    )

    return evidence


if __name__ == "__main__":

    print("\nSECURITY INSPECTION")
    print(json.dumps(
        security_inspection("AGENT004"),
        indent=2
    ))

    print("\nQUARTERLY ACCESS REVIEW")
    print(json.dumps(
        conduct_access_review("AGENT004"),
        indent=2
    ))

    print("\nSOC 2 READINESS EVIDENCE")
    print(json.dumps(
        generate_soc2_evidence("AGENT004"),
        indent=2
    ))