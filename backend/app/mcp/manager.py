from typing import Any
from datetime import timedelta
from app.db.models import MCPServer
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client


class MCPManager:
    async def discover_tools(self, server: MCPServer) -> list[dict[str, Any]]:
        if server.transport == "stdio":
            if not server.command:
                raise ValueError("Stdio MCP server command is not configured")
            parameters = StdioServerParameters(
                command=server.command,
                args=server.arguments or [],
            )
            async with stdio_client(parameters) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    return [self._serialize_tool(tool) for tool in result.tools]

        if server.transport in {"streamable_http", "sse"}:
            if not server.endpoint_reference:
                raise ValueError("Remote MCP server endpoint is not configured")
            async with streamable_http_client(server.endpoint_reference) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    return [self._serialize_tool(tool) for tool in result.tools]

        raise ValueError("Unsupported MCP transport")

    async def execute_tool(
        self,
        server: MCPServer,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_seconds: float = 30,
    ) -> dict[str, Any]:
        if server.transport == "stdio":
            if not server.command:
                raise ValueError("Stdio MCP server command is not configured")
            parameters = StdioServerParameters(command=server.command, args=server.arguments or [])
            async with stdio_client(parameters) as (read_stream, write_stream):
                async with ClientSession(
                    read_stream,
                    write_stream,
                    read_timeout_seconds=timedelta(seconds=timeout_seconds),
                ) as session:
                    await session.initialize()
                    return self._serialize_result(await session.call_tool(tool_name, arguments))

        if server.transport in {"streamable_http", "sse"}:
            if not server.endpoint_reference:
                raise ValueError("Remote MCP server endpoint is not configured")
            async with streamable_http_client(server.endpoint_reference) as (read_stream, write_stream, _):
                async with ClientSession(
                    read_stream,
                    write_stream,
                    read_timeout_seconds=timedelta(seconds=timeout_seconds),
                ) as session:
                    await session.initialize()
                    return self._serialize_result(await session.call_tool(tool_name, arguments))

        raise ValueError("Unsupported MCP transport")

    @staticmethod
    def _serialize_tool(tool: Any) -> dict[str, Any]:
        return {
            "name": getattr(tool, "name", ""),
            "description": getattr(tool, "description", ""),
            "inputSchema": getattr(tool, "inputSchema", {"type": "object"}),
            "risk_level": "read",
        }

    @staticmethod
    def _serialize_result(result: Any) -> dict[str, Any]:
        content = getattr(result, "content", [])
        serialized = []
        for item in content:
            serialized.append({
                "type": getattr(item, "type", "text"),
                "text": getattr(item, "text", str(item)),
            })
        return {"content": serialized, "isError": getattr(result, "isError", False)}
