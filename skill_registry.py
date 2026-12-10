import argparse
import json

from contextlib import closing
from database import get_connection, DB_PATH


def initialize_registry(db_path=DB_PATH):

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS agent_skills (
                    skill_name TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    required_permission TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Draft',
                    created_by TEXT NOT NULL,
                    reviewed_by TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    published_at DATETIME,
                    PRIMARY KEY (skill_name, version)
                )
            """)


def create_draft(
    skill_name,
    permission,
    prompt,
    db_path=DB_PATH
):

    initialize_registry(db_path)

    skill_name = skill_name.strip().lower()

    if not all([skill_name, permission.strip(), prompt.strip()]):
        return {
            "success": False,
            "reason": "Missing required fields"
        }

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            version = conn.execute("""
                SELECT COALESCE(MAX(version), 0) + 1
                FROM agent_skills
                WHERE skill_name = ?
            """, (skill_name,)).fetchone()[0]

            conn.execute("""
                INSERT INTO agent_skills (
                    skill_name,
                    version,
                    required_permission,
                    prompt,
                    status,
                    created_by
                )
                VALUES (?, ?, ?, ?, 'Draft', ?)
            """, (
                skill_name,
                version,
                permission,
                prompt,
                "DEMO-SKILL-AUTHOR"
            ))

            conn.execute("""
                INSERT INTO audit_logs
                (agent_id, action, resource, outcome)
                VALUES (?, ?, ?, ?)
            """, (
                "DEMO-SKILL-AUTHOR",
                "skill.create",
                f"{skill_name}:v{version}",
                "DRAFT_CREATED"
            ))

    return {
        "success": True,
        "skill_name": skill_name,
        "version": version,
        "status": "Draft"
    }


def publish_skill(
    skill_name,
    version,
    reviewer,
    db_path=DB_PATH
):

    initialize_registry(db_path)

    if reviewer != "DEMO-HUMAN-ADMIN":
        return {
            "success": False,
            "reason": "Unauthorized reviewer"
        }

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            skill = conn.execute("""
                SELECT * FROM agent_skills
                WHERE skill_name = ?
                AND version = ?
            """, (skill_name, version)).fetchone()

            if not skill:
                return {
                    "success": False,
                    "reason": "Skill not found"
                }

            if skill["status"] != "Draft":
                return {
                    "success": False,
                    "reason": "Skill already processed"
                }

            latest = conn.execute("""
                SELECT MAX(version)
                FROM agent_skills
                WHERE skill_name = ?
                AND status = 'Published'
            """, (skill_name,)).fetchone()[0]

            if latest is not None and version <= latest:
                return {
                    "success": False,
                    "reason": "Cannot publish an older version"
                }

            conn.execute("""
                UPDATE agent_skills
                SET status = 'Published',
                    reviewed_by = ?,
                    published_at = CURRENT_TIMESTAMP
                WHERE skill_name = ?
                AND version = ?
            """, (reviewer, skill_name, version))

            conn.execute("""
                INSERT INTO audit_logs
                (agent_id, action, resource, outcome)
                VALUES (?, ?, ?, ?)
            """, (
                reviewer,
                "skill.publish",
                f"{skill_name}:v{version}",
                "PUBLISHED"
            ))

    return {
        "success": True,
        "skill_name": skill_name,
        "version": version,
        "status": "Published"
    }


def read_registry(
    agent_id,
    skill_name=None,
    db_path=DB_PATH
):

    initialize_registry(db_path)

    action = (
        "skill.read"
        if skill_name
        else "skill.list"
    )

    resource = skill_name or "Skills Registry"

    with closing(get_connection(db_path)) as conn:
        with conn:

            conn.execute("BEGIN IMMEDIATE")

            def audit(outcome):

                conn.execute("""
                    INSERT INTO audit_logs
                    (agent_id, action, resource, outcome)
                    VALUES (?, ?, ?, ?)
                """, (
                    agent_id,
                    action,
                    resource,
                    outcome
                ))

            agent = conn.execute("""
                SELECT status FROM agents
                WHERE agent_id = ?
            """, (agent_id,)).fetchone()

            if not agent or agent["status"] != "Active":

                audit("DENIED: Unknown or inactive agent")

                return {
                    "authorized": False,
                    "reason": "Unknown or inactive agent"
                }

            permissions = {
                row["permission"]
                for row in conn.execute("""
                    SELECT permission
                    FROM agent_permissions
                    WHERE agent_id = ?
                """, (agent_id,)).fetchall()
            }

            rows = conn.execute("""
                SELECT s.*
                FROM agent_skills s
                WHERE s.status = 'Published'
                AND s.version = (
                    SELECT MAX(v.version)
                    FROM agent_skills v
                    WHERE v.skill_name = s.skill_name
                    AND v.status = 'Published'
                )
                ORDER BY s.skill_name
            """).fetchall()

            visible = [
                dict(row)
                for row in rows
                if row["required_permission"] in permissions
            ]

            if skill_name:

                skill = next(
                    (
                        item for item in visible
                        if item["skill_name"] == skill_name
                    ),
                    None
                )

                if not skill:

                    audit("DENIED: Skill unavailable")

                    return {
                        "authorized": False,
                        "reason": "Skill unavailable or permission denied"
                    }

                audit("SUCCESS")

                return {
                    "authorized": True,
                    "skill": skill
                }

            audit("SUCCESS")

            return {
                "authorized": True,
                "total_skills": len(visible),
                "skills": [
                    {
                        "skill_name": item["skill_name"],
                        "version": item["version"],
                        "required_permission":
                            item["required_permission"]
                    }
                    for item in visible
                ]
            }


def get_skill_history(db_path=DB_PATH):

    initialize_registry(db_path)

    with closing(get_connection(db_path)) as conn:

        rows = conn.execute("""
            SELECT * FROM agent_skills
            ORDER BY skill_name, version DESC
        """).fetchall()

        return [dict(row) for row in rows]


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    commands = parser.add_subparsers(
        dest="command",
        required=True
    )

    draft = commands.add_parser("draft")
    draft.add_argument("name")
    draft.add_argument("permission")
    draft.add_argument("prompt")

    publish = commands.add_parser("publish")
    publish.add_argument("name")
    publish.add_argument("version", type=int)

    commands.add_parser("history")

    args = parser.parse_args()

    if args.command == "draft":

        result = create_draft(
            args.name,
            args.permission,
            args.prompt
        )

    elif args.command == "publish":

        result = publish_skill(
            args.name,
            args.version,
            "DEMO-HUMAN-ADMIN"
        )

    else:

        result = get_skill_history()

    print(json.dumps(result, indent=2))