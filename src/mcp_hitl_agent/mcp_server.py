from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from mcp_hitl_agent.tools import MockMCPToolAdapter


adapter = MockMCPToolAdapter()
mcp = FastMCP(
    name="mock-files-db-mcp",
    instructions=(
        "Mock MCP server for filesystem and database operations. "
        "Destructive actions include delete_file and update_record."
    ),
)


@mcp.tool()
def read_file(path: str) -> dict:
    return adapter.read_file(path)


@mcp.tool()
def search_files(query: str) -> dict:
    return adapter.search_files(query)


@mcp.tool()
def delete_file(path: str) -> dict:
    return adapter.delete_file(path)


@mcp.tool()
def query_record(table: str, record_id: str) -> dict:
    return adapter.query_record(table, record_id)


@mcp.tool()
def search_records(table: str, query: str) -> dict:
    return adapter.search_records(table, query)


@mcp.tool()
def update_record(table: str, record_id: str, updates: dict) -> dict:
    return adapter.update_record(table, record_id, updates)


if __name__ == "__main__":
    mcp.run()
