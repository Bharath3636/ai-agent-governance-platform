from contextlib import closing
from database import get_connection, DB_PATH


def authorize(agent_id: str, permission: str, db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:

        agent = conn.execute("""
            SELECT * FROM agents
            WHERE agent_id = ?
        """, (agent_id,)).fetchone()

        if not agent:
            return {
                "authorized": False,
                "reason": "Unknown agent"
            }

        if agent["status"] != "Active":
            return {
                "authorized": False,
                "reason": "Agent is inactive"
            }

        access = conn.execute("""
            SELECT 1 FROM agent_permissions
            WHERE agent_id = ?
            AND permission = ?
        """, (agent_id, permission)).fetchone()

        if not access:
            return {
                "authorized": False,
                "reason": "Permission denied"
            }

        return {
            "authorized": True,
            "agent": agent["name"],
            "permission": permission
        }


if __name__ == "__main__":

    scenarios = [
        ("AGENT001", "employee.read"),
        ("AGENT002", "employee.read"),
        ("AGENT002", "finance.read"),
        ("AGENT004", "security.inspect"),
        ("AGENT005", "employee.read"),
        ("UNKNOWN", "employee.read")
    ]

    for agent_id, permission in scenarios:

        result = authorize(agent_id, permission)

        print(f"\nAgent: {agent_id}")
        print(f"Requested permission: {permission}")
        print(f"Result: {result}")