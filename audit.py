from contextlib import closing
from database import get_connection, DB_PATH


def log_event(agent_id, action, resource, outcome, db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:
        with conn:
            conn.execute("""
                INSERT INTO audit_logs
                (agent_id, action, resource, outcome)
                VALUES (?, ?, ?, ?)
            """, (agent_id, action, resource, outcome))


def get_audit_logs(db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:

        rows = conn.execute("""
            SELECT * FROM audit_logs
            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]


if __name__ == "__main__":

    logs = get_audit_logs()

    print("\nENTERPRISE AGENT AUDIT LOGS\n")

    for log in logs:
        print(
            f"{log['timestamp']} | "
            f"{log['agent_id']} | "
            f"{log['action']} | "
            f"{log['resource']} | "
            f"{log['outcome']}"
        )