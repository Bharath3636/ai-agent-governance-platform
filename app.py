import json

import streamlit as st

from contextlib import closing

from database import (
    DB_PATH,
    initialize_database,
    get_connection
)

from approvals import (
    request_approval,
    get_approvals,
    decide_approval
)

from workflows import (
    execute_approved_action,
    get_workflow_executions
)

from audit import get_audit_logs

from security import (
    security_inspection,
    conduct_access_review,
    generate_soc2_evidence
)

from skill_registry import (
    create_draft,
    publish_skill,
    get_skill_history
)


st.set_page_config(
    page_title="AI Agent Governance",
    page_icon="🛡️",
    layout="wide"
)


if not DB_PATH.exists():
    initialize_database()


def query(sql, params=()):

    with closing(get_connection()) as conn:

        rows = conn.execute(
            sql, params
        ).fetchall()

        return [dict(row) for row in rows]


def count(sql):

    with closing(get_connection()) as conn:

        return conn.execute(sql).fetchone()[0]


def show_result(result):

    if result.get(
        "success",
        result.get("authorized", False)
    ):
        st.success(
            result.get("message", "Operation successful")
        )
    else:
        st.error(
            result.get("reason", "Operation failed")
        )

    st.json(result)


st.sidebar.title("Enterprise Governance")

st.sidebar.caption(
    "AI-first Internal Operations Platform"
)

page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Overview",
        "Agent Management",
        "Employee Directory",
        "Approval Center",
        "Security & Compliance",
        "Agent Skills Registry",
        "Audit Logs"
    ]
)

st.sidebar.divider()

st.sidebar.success("Platform Online")

st.sidebar.info(
    "Local administrator demonstration. "
    "All enterprise data and identities are simulated."
)

st.title("AI Agent Governance & Internal Systems")

st.caption(
    "MCP | Identity Governance | Human Approvals | "
    "Security Monitoring | Business Automation"
)


# EXECUTIVE OVERVIEW

if page == "Executive Overview":

    st.header("Executive Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Registered Agents",
        count("SELECT COUNT(*) FROM agents")
    )

    col2.metric(
        "Active Agents",
        count("""
            SELECT COUNT(*) FROM agents
            WHERE status = 'Active'
        """)
    )

    col3.metric(
        "Employees",
        count("SELECT COUNT(*) FROM employees")
    )

    col4.metric(
        "Pending Approvals",
        count("""
            SELECT COUNT(*) FROM approvals
            WHERE status = 'Pending'
        """)
    )

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        "Audit Events",
        count("SELECT COUNT(*) FROM audit_logs")
    )

    col6.metric(
        "Denied Requests",
        count("""
            SELECT COUNT(*) FROM audit_logs
            WHERE outcome LIKE 'DENIED:%'
        """)
    )

    col7.metric(
        "Missing MFA",
        count("""
            SELECT COUNT(*) FROM employees
            WHERE status = 'Active'
            AND mfa_enabled = 0
        """)
    )

    col8.metric(
        "Executed Workflows",
        len(get_workflow_executions())
    )

    st.divider()

    st.subheader("Platform Architecture")

    st.code("""
Employee Service Requests
          |
          v
      MCP Server
          |
          v
 Agent Permission Engine
          |
          v
 Human Approval Engine
          |
          v
 Business Workflow Engine
          |
          v
 SQLite Audit & Security Reports
    """)

    st.subheader("Recent Agent Activity")

    st.dataframe(
        get_audit_logs()[:10],
        width="stretch"
    )


# AGENT MANAGEMENT

elif page == "Agent Management":

    st.header("Agent Management")

    agents = query("""
        SELECT * FROM agents
        ORDER BY agent_id
    """)

    st.dataframe(
        agents,
        width="stretch"
    )

    st.subheader("Agent Permission Inventory")

    permissions = query("""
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
    """)

    st.dataframe(
        permissions,
        width="stretch"
    )

    st.info(
        "Agent permissions follow a deny-by-default "
        "authorization model."
    )


# EMPLOYEE DIRECTORY

elif page == "Employee Directory":

    st.header("Employee Directory")

    employees = query("""
        SELECT * FROM employees
        ORDER BY employee_id
    """)

    for employee in employees:

        employee["mfa_enabled"] = (
            "Enabled"
            if employee["mfa_enabled"]
            else "Disabled"
        )

    st.dataframe(
        employees,
        width="stretch"
    )

    st.subheader("Employees Requiring MFA Remediation")

    violations = query("""
        SELECT employee_id, name, department
        FROM employees
        WHERE status = 'Active'
        AND mfa_enabled = 0
    """)

    if violations:

        st.warning(
            f"{len(violations)} employee(s) without MFA"
        )

        st.dataframe(
            violations,
            width="stretch"
        )

    else:
        st.success("No active employee MFA violations")


# APPROVAL CENTER

elif page == "Approval Center":

    st.header("Human Approval Center")

    request_tab, decision_tab, execution_tab = st.tabs([
        "Create Request",
        "Review Approvals",
        "Execute Workflows"
    ])

    with request_tab:

        with st.form("request_form"):

            agent_id = st.selectbox(
                "Requesting Agent",
                [
                    "AGENT001",
                    "AGENT002",
                    "AGENT003",
                    "AGENT004",
                    "AGENT005"
                ]
            )

            action = st.selectbox(
                "Requested Action",
                [
                    "employee.onboard",
                    "employee.offboard",
                    "software.request",
                    "travel.request"
                ]
            )

            resource = st.text_input(
                "Target Resource",
                placeholder="EMP001 or EMP001:Slack"
            )

            submitted = st.form_submit_button(
                "Submit for Human Approval"
            )

            if submitted:

                if not resource.strip():

                    st.error("Target resource is required")

                else:

                    result = request_approval(
                        agent_id,
                        action,
                        resource.strip()
                    )

                    show_result(result)

    with decision_tab:

        approvals = get_approvals()

        st.dataframe(
            approvals,
            width="stretch"
        )

        pending = [
            item for item in approvals
            if item["status"] == "Pending"
        ]

        if pending:

            with st.form("decision_form"):

                selected = st.selectbox(
                    "Select Pending Approval",
                    pending,
                    format_func=lambda item: (
                        f"#{item['id']} | "
                        f"{item['action']} | "
                        f"{item['resource']}"
                    )
                )

                decision = st.radio(
                    "Human Decision",
                    ["Approved", "Rejected"]
                )

                submitted = st.form_submit_button(
                    "Submit Decision"
                )

                if submitted:

                    result = decide_approval(
                        selected["id"],
                        decision,
                        "DEMO-HUMAN-ADMIN"
                    )

                    show_result(result)

                    st.caption(
                        "Refresh the page to update the list."
                    )

        else:
            st.info("No pending approvals")

    with execution_tab:

        approved = [
            item for item in get_approvals()
            if item["status"] == "Approved"
        ]

        if approved:

            selected = st.selectbox(
                "Select Approved Workflow",
                approved,
                format_func=lambda item: (
                    f"#{item['id']} | "
                    f"{item['action']} | "
                    f"{item['resource']}"
                )
            )

            executing_agent = st.selectbox(
                "Executing Agent",
                [
                    "AGENT001",
                    "AGENT002",
                    "AGENT003",
                    "AGENT004",
                    "AGENT005"
                ]
            )

            if st.button("Execute Approved Workflow"):

                result = execute_approved_action(
                    executing_agent,
                    selected["id"]
                )

                show_result(result)

        else:
            st.info("No approved workflows awaiting execution")

        st.subheader("Workflow Execution History")

        st.dataframe(
            get_workflow_executions(),
            width="stretch"
        )


# SECURITY AND COMPLIANCE

elif page == "Security & Compliance":

    st.header("Security & Compliance")

    inspection_tab, review_tab, evidence_tab = st.tabs([
        "Security Inspection",
        "Quarterly Access Review",
        "SOC 2 Evidence"
    ])

    with inspection_tab:

        if st.button("Run Security Inspection"):

            st.session_state["inspection"] = (
                security_inspection("AGENT004")
            )

        if "inspection" in st.session_state:

            result = st.session_state["inspection"]

            if result.get("authorized"):

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Total Findings",
                    result["total_findings"]
                )

                col2.metric(
                    "High Risk",
                    result["high_risk"]
                )

                col3.metric(
                    "Medium Risk",
                    result["medium_risk"]
                )

                st.dataframe(
                    result["findings"],
                    width="stretch"
                )

            else:
                show_result(result)

    with review_tab:

        if st.button("Generate Access Review"):

            st.session_state["access_review"] = (
                conduct_access_review("AGENT004")
            )

        if "access_review" in st.session_state:

            result = st.session_state["access_review"]

            if result.get("authorized"):

                st.write(
                    "Review Period:",
                    result["review_period"]
                )

                st.write(
                    "Status:",
                    result["review_status"]
                )

                st.metric(
                    "Revocation Candidates",
                    result["revocation_candidates"]
                )

                st.dataframe(
                    result["review_items"],
                    width="stretch"
                )

            else:
                show_result(result)

    with evidence_tab:

        if st.button("Generate SOC 2 Evidence"):

            st.session_state["soc2_evidence"] = (
                generate_soc2_evidence("AGENT004")
            )

        if "soc2_evidence" in st.session_state:

            evidence = st.session_state["soc2_evidence"]

            st.json(evidence)

            if evidence.get("authorized"):

                st.download_button(
                    "Download Evidence JSON",
                    data=json.dumps(
                        evidence,
                        indent=2
                    ),
                    file_name="soc2_readiness_evidence.json",
                    mime="application/json"
                )

            st.warning(
                "Simulated readiness evidence only. "
                "Not a formal SOC 2 audit."
            )


# AGENT SKILLS REGISTRY

elif page == "Agent Skills Registry":

    st.header("Agent Skills & Prompt Registry")

    history_tab, draft_tab, publish_tab = st.tabs([
        "Version History",
        "Create Draft",
        "Review & Publish"
    ])

    with history_tab:

        st.dataframe(
            get_skill_history(),
            width="stretch"
        )

    with draft_tab:

        with st.form("skill_draft_form"):

            skill_name = st.text_input("Skill Name")

            available_permissions = query("""
                SELECT DISTINCT permission
                FROM agent_permissions
                ORDER BY permission
            """)

            permission = st.selectbox(
                "Required Permission",
                [
                    item["permission"]
                    for item in available_permissions
                ]
            )

            prompt = st.text_area(
                "Agent Prompt",
                height=200
            )

            submitted = st.form_submit_button(
                "Create Draft Version"
            )

            if submitted:

                result = create_draft(
                    skill_name,
                    permission,
                    prompt
                )

                show_result(result)

    with publish_tab:

        drafts = [
            item for item in get_skill_history()
            if item["status"] == "Draft"
        ]

        if drafts:

            selected = st.selectbox(
                "Select Draft",
                drafts,
                format_func=lambda item: (
                    f"{item['skill_name']} "
                    f"v{item['version']}"
                )
            )

            st.write(
                "Required Permission:",
                selected["required_permission"]
            )

            st.code(
                selected["prompt"],
                language="text"
            )

            reviewed = st.checkbox(
                "I have reviewed this prompt"
            )

            if st.button(
                "Publish Skill",
                disabled=not reviewed
            ):

                result = publish_skill(
                    selected["skill_name"],
                    selected["version"],
                    "DEMO-HUMAN-ADMIN"
                )

                show_result(result)

        else:
            st.info("No draft skills awaiting publication")


# AUDIT LOGS

elif page == "Audit Logs":

    st.header("Enterprise Audit Logs")

    logs = get_audit_logs()

    search = st.text_input(
        "Search Agent, Action or Resource"
    )

    outcome = st.selectbox(
        "Filter Outcome",
        [
            "All",
            "SUCCESS",
            "DENIED",
            "PENDING_APPROVAL",
            "APPROVED",
            "REJECTED",
            "EXECUTED",
            "PUBLISHED",
            "DRAFT_CREATED"
        ]
    )

    filtered = logs

    if search:

        filtered = [
            log for log in filtered
            if search.lower() in (
                log["agent_id"] + " " +
                log["action"] + " " +
                log["resource"]
            ).lower()
        ]

    if outcome != "All":

        filtered = [
            log for log in filtered
            if log["outcome"].startswith(outcome)
        ]

    st.metric("Matching Audit Events", len(filtered))

    st.dataframe(
        filtered,
        width="stretch"
    )

    st.download_button(
        "Export Audit Logs",
        data=json.dumps(filtered, indent=2),
        file_name="enterprise_audit_logs.json",
        mime="application/json"
    )


st.divider()

st.caption(
    "AI Agent Governance Platform | "
    "Enterprise IT Automation Portfolio Project"
)
