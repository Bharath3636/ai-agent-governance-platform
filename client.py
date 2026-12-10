import asyncio
import json
import sys

from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def test_agent(agent_id, tool_name, arguments, expected):

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[
            str(Path(__file__).with_name("server.py")),
            "--agent-id",
            agent_id
        ]
    )

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                tool_name,
                arguments=arguments
            )

            if result.isError:
                raise RuntimeError(str(result.content))

            response = json.loads(result.content[0].text)

            print("\n" + "=" * 60)
            print(f"AGENT: {agent_id}")
            print(f"TOOL: {tool_name}")

            print(json.dumps(response, indent=2))

            assert response["authorized"] is expected

            if not expected:
                assert "employee" not in response
                assert "violations" not in response

            print("TEST PASSED")


async def main():

    await test_agent(
        "AGENT001",
        "get_employee",
        {"employee_id": "EMP001"},
        True
    )

    await test_agent(
        "AGENT002",
        "get_employee",
        {"employee_id": "EMP001"},
        False
    )

    await test_agent(
        "AGENT004",
        "check_mfa_compliance",
        {},
        True
    )

    await test_agent(
        "AGENT001",
        "check_mfa_compliance",
        {},
        False
    )

    await test_agent(
        "AGENT005",
        "get_employee",
        {"employee_id": "EMP001"},
        False
    )

    await test_agent(
        "UNKNOWN",
        "get_employee",
        {"employee_id": "EMP001"},
        False
    )

    print("\nALL MCP GOVERNANCE TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())