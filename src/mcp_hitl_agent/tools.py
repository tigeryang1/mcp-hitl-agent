from __future__ import annotations

from copy import deepcopy
from typing import Any

from mcp_hitl_agent import mock_data
from mcp_hitl_agent.models import ToolResult


class MockMCPToolAdapter:
    def __init__(self) -> None:
        self.files = deepcopy(mock_data.FILES)
        self.database = deepcopy(mock_data.DATABASE)

    def read_file(self, path: str) -> ToolResult:
        if path not in self.files:
            return {"success": False, "error": {"code": "FILE_NOT_FOUND", "message": f"File {path} was not found."}}
        return {"success": True, "data": {"path": path, "content": self.files[path]}}

    def search_files(self, query: str) -> ToolResult:
        lowered = query.lower().replace(" ", "_")
        matches = [path for path in self.files if lowered in path.lower() or query.lower() in path.lower()]
        return {"success": True, "data": {"query": query, "matches": matches}}

    def delete_file(self, path: str) -> ToolResult:
        if path not in self.files:
            return {"success": False, "error": {"code": "FILE_NOT_FOUND", "message": f"File {path} was not found."}}
        del self.files[path]
        return {"success": True, "data": {"path": path, "deleted": True}}

    def query_record(self, table: str, record_id: str) -> ToolResult:
        table_rows = self.database.get(table, {})
        if record_id not in table_rows:
            return {
                "success": False,
                "error": {"code": "RECORD_NOT_FOUND", "message": f"Record {record_id} was not found in {table}."},
            }
        return {"success": True, "data": {"table": table, "record": deepcopy(table_rows[record_id])}}

    def search_records(self, table: str, query: str) -> ToolResult:
        table_rows = self.database.get(table, {})
        lowered = query.lower()
        matches = [
            row["id"]
            for row in table_rows.values()
            if lowered in row["id"].lower() or lowered in str(row).lower()
        ]
        return {"success": True, "data": {"table": table, "query": query, "matches": matches}}

    def update_record(self, table: str, record_id: str, updates: dict[str, Any]) -> ToolResult:
        table_rows = self.database.get(table, {})
        if record_id not in table_rows:
            return {
                "success": False,
                "error": {"code": "RECORD_NOT_FOUND", "message": f"Record {record_id} was not found in {table}."},
            }
        table_rows[record_id].update(updates)
        return {"success": True, "data": {"table": table, "record": deepcopy(table_rows[record_id])}}
