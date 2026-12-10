import asyncio
from uuid import uuid4

from approvals import request_approval, decide_approval
from client import test_agent


async def main():

    agent_id = "AGENT002"
    resource = f"EMP002:Mountain View:{uuid4().hex[:8]}"

    request = request_approval(
        agent_id,
        "travel.request",
        resource
    )

    assert request["authorized"] is True

    approval_id = request["approval_id"]

    print(f"\nNEW APPROVAL ID: {approval_id}")

    print("\nTEST 1: Block execution before approval")

    await test_agent(
        agent_id,
        "execute_workflow",
        {"approval_id": approval_id},
        False
    )

    print("\nTEST 2: Human approval")

    decision = decide_approval(
        approval_id,
        "Approved",
        "DEMO-HUMAN-ADMIN"
    )

    assert decision["success"] is True

    print(decision)

    print("\nTEST 3: Execute approved workflow")

    await test_agent(
        agent_id,
        "execute_workflow",
        {"approval_id": approval_id},
        True
    )

    print("\nTEST 4: Prevent duplicate execution")

    await test_agent(
        agent_id,
        "execute_workflow",
        {"approval_id": approval_id},
        False
    )

    print("\nALL END-TO-END WORKFLOW TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())