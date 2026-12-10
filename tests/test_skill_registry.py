import pytest

from database import initialize_database

from skill_registry import (
    create_draft,
    publish_skill,
    read_registry,
    get_skill_history
)


@pytest.fixture
def db(tmp_path):

    path = tmp_path / "skills_test.db"

    initialize_database(path)

    return path


def create_skill(db):

    return create_draft(
        "employee_lookup",
        "employee.read",
        "Retrieve authorized employee records.",
        db
    )


def publish(db, version=1):

    return publish_skill(
        "employee_lookup",
        version,
        "DEMO-HUMAN-ADMIN",
        db
    )


def test_create_draft(db):

    result = create_skill(db)

    assert result["success"] is True
    assert result["version"] == 1
    assert result["status"] == "Draft"


def test_draft_not_visible(db):

    create_skill(db)

    result = read_registry(
        "AGENT001",
        "employee_lookup",
        db
    )

    assert result["authorized"] is False


def test_publish_skill(db):

    create_skill(db)

    result = publish(db)

    assert result["success"] is True
    assert result["status"] == "Published"


def test_unauthorized_publication(db):

    create_skill(db)

    result = publish_skill(
        "employee_lookup",
        1,
        "AGENT001",
        db
    )

    assert result["success"] is False


def test_authorized_skill_access(db):

    create_skill(db)
    publish(db)

    result = read_registry(
        "AGENT001",
        "employee_lookup",
        db
    )

    assert result["authorized"] is True
    assert result["skill"]["version"] == 1


def test_unauthorized_skill_access(db):

    create_skill(db)
    publish(db)

    result = read_registry(
        "AGENT002",
        "employee_lookup",
        db
    )

    assert result["authorized"] is False
    assert "skill" not in result


def test_version_increment(db):

    create_skill(db)

    result = create_skill(db)

    assert result["version"] == 2


def test_latest_published_version(db):

    create_skill(db)
    publish(db)

    create_draft(
        "employee_lookup",
        "employee.read",
        "Improved employee lookup instructions.",
        db
    )

    publish(db, 2)

    result = read_registry(
        "AGENT001",
        "employee_lookup",
        db
    )

    assert result["skill"]["version"] == 2


def test_version_history_preserved(db):

    create_skill(db)
    publish(db)

    create_skill(db)
    publish(db, 2)

    history = get_skill_history(db)

    assert len(history) == 2


def test_inactive_agent_denied(db):

    create_skill(db)
    publish(db)

    result = read_registry(
        "AGENT005",
        "employee_lookup",
        db
    )

    assert result["authorized"] is False


def test_unknown_agent_denied(db):

    result = read_registry(
        "UNKNOWN",
        db_path=db
    )

    assert result["authorized"] is False


def test_duplicate_publication_denied(db):

    create_skill(db)
    publish(db)

    result = publish(db)

    assert result["success"] is False


def test_skill_list_filtered(db):

    create_skill(db)
    publish(db)

    result = read_registry(
        "AGENT002",
        db_path=db
    )

    assert result["authorized"] is True
    assert result["total_skills"] == 0


def test_unpublished_update_not_visible(db):

    create_skill(db)
    publish(db)
    create_skill(db)

    result = read_registry(
        "AGENT001",
        "employee_lookup",
        db
    )

    assert result["skill"]["version"] == 1


def test_old_permission_cannot_bypass_new_version(db):

    create_skill(db)
    publish(db)

    create_draft(
        "employee_lookup",
        "security.inspect",
        "Restricted security instructions.",
        db
    )

    publish(db, 2)

    result = read_registry(
        "AGENT001",
        "employee_lookup",
        db
    )

    assert result["authorized"] is False