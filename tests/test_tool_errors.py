import logging

import pytest

from mcp.server.mcpserver.exceptions import ToolError

from wagtail_mcp.errors import APIError
from wagtail_mcp.tools.common import READ_ONLY, WRITE, wagtail_tool


class DummyServer:
    def tool(self, *, name, description, annotations):
        def decorator(fn):
            return fn

        return decorator


def test_unexpected_error_becomes_tool_error_and_is_logged(caplog):
    @wagtail_tool(DummyServer(), name="broken_write", description="", annotations=WRITE)
    def broken_write():
        raise RuntimeError("boom")

    with caplog.at_level(logging.ERROR):
        with pytest.raises(ToolError) as excinfo:
            broken_write()

    msg = str(excinfo.value)
    assert "Internal Server Error (500)" in msg
    assert "boom" not in msg
    assert "RuntimeError: boom" in caplog.text
    assert "may or may not have been saved" in msg
    assert "Unexpected error in Wagtail MCP tool broken_write" in caplog.text
    assert isinstance(excinfo.value.__cause__, RuntimeError)


def test_unexpected_error_read_only_tool_hint():
    @wagtail_tool(
        DummyServer(), name="broken_read", description="", annotations=READ_ONLY
    )
    def broken_read():
        raise KeyError("data")

    with pytest.raises(ToolError) as excinfo:
        broken_read()

    msg = str(excinfo.value)
    assert "Internal Server Error (500)" in msg
    assert "KeyError" not in msg
    assert "server logs" in msg
    assert "may or may not have been saved" not in msg


def test_api_error_still_uses_format_api_error():
    @wagtail_tool(DummyServer(), name="missing", description="", annotations=READ_ONLY)
    def missing():
        raise APIError(404, {"title": "Not Found", "status": 404})

    with pytest.raises(ToolError) as excinfo:
        missing()

    msg = str(excinfo.value)
    assert "Not Found (404)" in msg
    assert "list the parent collection" in msg


def test_tool_error_passes_through_unchanged():
    @wagtail_tool(DummyServer(), name="invalid", description="", annotations=WRITE)
    def invalid():
        raise ToolError("field is required")

    with pytest.raises(ToolError, match="^field is required$"):
        invalid()
