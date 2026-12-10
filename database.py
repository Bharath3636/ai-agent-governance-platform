import sqlite3
from pathlib import Path
from contextlib import closing

DB_PATH = Path(__file__).resolve().parent / "data" / "governance.db"


def get_connection(db_path=DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def initialize_database(db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.executescript("""
            CREATE TABLE IF NOT EXISTS employees (
                employee_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                status TEXT NOT NULL,
                mfa_enabled INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agents (
                agent_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                status TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_permissions (
                agent_id TEXT NOT NULL,
                permission TEXT NOT NULL,
                PRIMARY KEY (agent_id, permission),
                FOREIGN KEY (agent_id)
                    REFERENCES agents(agent_id)
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                action TEXT NOT NULL,
                resource TEXT NOT NULL,
                outcome TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS approvals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                action TEXT NOT NULL,
                resource TEXT NOT NULL,
                status TEXT DEFAULT 'Pending',
                requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                approved_by TEXT
            );
            """)

            conn.executemany("""
                INSERT OR IGNORE INTO employees
                VALUES (?, ?, ?, ?, ?)
            """, [
                ("EMP001", "Alex Morgan", "IT", "Active", 1),
                ("EMP002", "Sarah Wilson", "Finance", "Active", 0),
                ("EMP003", "David Chen", "HR", "Inactive", 1)
            ])

            conn.executemany("""
                INSERT OR IGNORE INTO agents
                VALUES (?, ?, ?, ?)
            """, [
                ("AGENT001", "IT Operations Agent", "IT", "Active"),
                ("AGENT002", "Finance Agent", "Finance", "Active"),
                ("AGENT003", "HR Agent", "HR", "Active"),
                ("AGENT004", "Security Agent", "Security", "Active"),
                ("AGENT005", "Disabled Agent", "IT", "Inactive")
            ])

            conn.executemany("""
                INSERT OR IGNORE INTO agent_permissions
                VALUES (?, ?)
            """, [
                ("AGENT001", "employee.read"),
                ("AGENT001", "software.request"),
                ("AGENT001", "device.read"),

                ("AGENT002", "finance.read"),
                ("AGENT002", "travel.request"),

                ("AGENT003", "employee.read"),
                ("AGENT003", "employee.onboard"),
                ("AGENT003", "employee.offboard"),

                ("AGENT004", "security.inspect"),
                ("AGENT004", "audit.read"),
                ("AGENT004", "access.review"),

                ("AGENT005", "employee.read")
            ])

    print("Database initialized successfully")


if __name__ == "__main__":
    initialize_database()