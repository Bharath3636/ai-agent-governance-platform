from contextlib import closing
from database import get_connection, DB_PATH


def execute_approved_action(agent_id, approval_id, db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            def deny(reason, action="workflow.execute", resource=None):

                conn.execute("""
                    INSERT INTO audit_logs
                    (agent_id, action, resource, outcome)
                    VALUES (?, ?, ?, ?)
                """, (
                    agent_id,
                    action,
                    resource or str(approval_id),
                    "DENIED: " + reason
                ))

                return {
                    "authorized": False,
                    "reason": reason
                }

            approval = conn.execute("""
                SELECT * FROM approvals
                WHERE id = ?
            """, (approval_id,)).fetchone()

            if not approval:
                return deny("Approval not found")

            action = approval["action"]
            resource = approval["resource"]

            if approval["agent_id"] != agent_id:
                return deny(
                    "Approval belongs to another agent",
                    action,
                    resource
                )

            if approval["status"] != "Approved":
                return deny(
                    "Approval status: " + approval["status"],
                    action,
                    resource
                )

            if approval["approved_by"] != "DEMO-HUMAN-ADMIN":
                return deny(
                    "Invalid human approval",
                    action,
                    resource
                )

            permission = conn.execute("""
                SELECT 1
                FROM agents a
                JOIN agent_permissions p
                    ON a.agent_id = p.agent_id
                WHERE a.agent_id = ?
                AND a.status = 'Active'
                AND p.permission = ?
            """, (agent_id, action)).fetchone()

            if not permission:
                return deny(
                    "Agent permission revoked or inactive",
                    action,
                    resource
                )

            conn.execute("""
                CREATE TABLE IF NOT EXISTS workflow_executions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    approval_id INTEGER UNIQUE NOT NULL,
                    agent_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    resource TEXT NOT NULL,
                    result TEXT NOT NULL,
                    executed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (approval_id)
                        REFERENCES approvals(id)
                )
            """)

            if action in {
                "employee.offboard",
                "employee.onboard"
            }:

                employee = conn.execute("""
                    SELECT * FROM employees
                    WHERE employee_id = ?
                """, (resource.upper(),)).fetchone()

                if not employee:
                    return deny(
                        "Employee not found",
                        action,
                        resource
                    )

                new_status = (
                    "Inactive"
                    if action == "employee.offboard"
                    else "Active"
                )

                conn.execute("""
                    UPDATE employees
                    SET status = ?
                    WHERE employee_id = ?
                """, (new_status, resource.upper()))

                message = (
                    f"Employee {resource} status "
                    f"updated to {new_status}"
                )

            elif action == "software.request":

                message = (
                    f"Simulated software request fulfilled: "
                    f"{resource}"
                )

            elif action == "travel.request":

                message = (
                    f"Simulated travel request processed: "
                    f"{resource}"
                )

            else:
                return deny(
                    "Unsupported workflow",
                    action,
                    resource
                )

            conn.execute("""
                INSERT INTO workflow_executions
                (
                    approval_id,
                    agent_id,
                    action,
                    resource,
                    result
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                approval_id,
                agent_id,
                action,
                resource,
                message
            ))

            conn.execute("""
                UPDATE approvals
                SET status = 'Executed'
                WHERE id = ?
            """, (approval_id,))

            conn.execute("""
                INSERT INTO audit_logs
                (agent_id, action, resource, outcome)
                VALUES (?, ?, ?, ?)
            """, (
                agent_id,
                action,
                resource,
                "EXECUTED"
            ))

    return {
        "authorized": True,
        "approval_id": approval_id,
        "status": "Executed",
        "action": action,
        "resource": resource,
        "message": message
    }


def get_workflow_executions(db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:

        exists = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            AND name = 'workflow_executions'
        """).fetchone()

        if not exists:
            return []

        rows = conn.execute("""
            SELECT * FROM workflow_executions
            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]