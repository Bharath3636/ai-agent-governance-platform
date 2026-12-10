import argparse

from contextlib import closing
from mcp.server.fastmcp import FastMCP

from database import get_connection
from governance import authorize
from audit import log_event
from approvals import request_approval
from workflows import execute_approved_action
from skill_registry import read_registry

from security import (
    security_inspection,
    conduct_access_review,
    generate_soc2_evidence
)


def create_server(agent_id: str):

    mcp = FastMCP("Enterprise Agent Governance")

    def check_access(permission, resource):

        result = authorize(agent_id, permission)

        if not result["authorized"]:

            log_event(
                agent_id,
                permission,
                resource,
                "DENIED: " + result["reason"]
            )

        return result

    @mcp.tool()
    def system_health() -> dict:
        """Check governance platform availability."""

        return {
            "status": "Healthy",
            "version": "6.0.0"
        }

    @mcp.tool()
    def get_employee(employee_id: str) -> dict:
        """Retrieve an authorized employee record."""

        employee_id = employee_id.upper()

        access = check_access(
            "employee.read", employee_id
        )

        if not access["authorized"]:
            return access

        with closing(get_connection()) as conn:

            employee = conn.execute("""
                SELECT * FROM employees
                WHERE employee_id = ?
            """, (employee_id,)).fetchone()

        if not employee:

            log_event(
                agent_id,
                "employee.read",
                employee_id,
                "NOT_FOUND"
            )

            return {
                "authorized": True,
                "error": "Employee not found"
            }

        record = dict(employee)

        record["mfa_enabled"] = bool(
            record["mfa_enabled"]
        )

        log_event(
            agent_id,
            "employee.read",
            employee_id,
            "SUCCESS"
        )

        return {
            "authorized": True,
            "employee": record
        }

    @mcp.tool()
    def check_mfa_compliance() -> dict:
        """Inspect active employee MFA compliance."""

        access = check_access(
            "security.inspect",
            "Employee MFA Records"
        )

        if not access["authorized"]:
            return access

        with closing(get_connection()) as conn:

            rows = conn.execute("""
                SELECT * FROM employees
                WHERE status = 'Active'
                AND mfa_enabled = 0
            """).fetchall()

        violations = []

        for row in rows:

            record = dict(row)

            record["mfa_enabled"] = bool(
                record["mfa_enabled"]
            )

            violations.append(record)

        log_event(
            agent_id,
            "security.inspect",
            "Employee MFA Records",
            "SUCCESS"
        )

        return {
            "authorized": True,
            "compliant": len(violations) == 0,
            "violations": violations,
            "total_violations": len(violations)
        }

    @mcp.tool()
    def request_sensitive_action(
        action: str,
        resource: str
    ) -> dict:
        """Request human approval for a sensitive action."""

        return request_approval(
            agent_id, action, resource
        )

    @mcp.tool()
    def execute_workflow(approval_id: int) -> dict:
        """Execute a previously approved workflow."""

        return execute_approved_action(
            agent_id, approval_id
        )

    @mcp.tool()
    def run_security_inspection() -> dict:
        """Inspect enterprise security findings."""

        return security_inspection(agent_id)

    @mcp.tool()
    def run_access_review() -> dict:
        """Generate quarterly access review candidates."""

        return conduct_access_review(agent_id)

    @mcp.tool()
    def export_soc2_evidence() -> dict:
        """Generate simulated SOC 2 readiness evidence."""

        return generate_soc2_evidence(agent_id)

    @mcp.tool()
    def list_agent_skills() -> dict:
        """List published skills available to this agent."""

        return read_registry(agent_id)

    @mcp.tool()
    def get_agent_skill(skill_name: str) -> dict:
        """Retrieve an authorized published agent skill."""

        return read_registry(
            agent_id,
            skill_name.strip().lower()
        )

    return mcp


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--agent-id",
        required=True
    )

    args = parser.parse_args()

    server = create_server(args.agent_id)

    server.run(transport="stdio")