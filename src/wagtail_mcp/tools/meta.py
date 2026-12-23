"""whoami, schema discovery, and the ``api_call`` / ``api_schema`` escape hatch."""

from wagtail_mcp import dispatch
from wagtail_mcp.errors import APIError
from wagtail_mcp.tools.common import READ_ONLY, WRITE, wagtail_tool


def register(server):
    @wagtail_tool(
        server,
        name="whoami",
        annotations=READ_ONLY,
        description="Return the Wagtail user the API token belongs to (username, "
        "email, permissions flags). Call this first to confirm that "
        "authentication against the project's v3 API works.",
    )
    def whoami() -> dict:
        return dispatch.call_operation("whoami")

    @wagtail_tool(
        server,
        name="schema_list",
        annotations=READ_ONLY,
        description="List all content types the v3 API exposes on this project "
        "(page types and API-enabled snippet types), as "
        "'app_label.ModelName' strings.",
    )
    def schema_list() -> dict:
        return dispatch.call_operation("schema_list")

    @wagtail_tool(
        server,
        name="schema_detail",
        annotations=READ_ONLY,
        description="Get the full field schema for one content type (e.g. "
        "'wagtail_mcp_test.ContentPage') including required fields. Call "
        "before creating or updating instances of that type.",
    )
    def schema_detail(type_name: str) -> dict:
        return dispatch.call_operation(
            "schema_detail", path_params={"type_name": type_name}
        )

    @wagtail_tool(
        server,
        name="api_schema",
        annotations=READ_ONLY,
        description="List v3 operation IDs, methods, paths and schema components, "
        "or pass `component` to read one schema. Use the operation IDs "
        "and path parameters with api_call.",
    )
    def api_schema(component: str | None = None) -> dict:
        doc = dispatch.openapi()
        schemas = doc.get("components", {}).get("schemas", {})
        if component is None:
            return {
                "paths": sorted(doc["paths"]),
                "operations": {
                    name: {"method": method.upper(), "path": path}
                    for name, (method, path) in dispatch.operation_map().items()
                },
                "components": sorted(schemas),
            }
        try:
            return schemas[component]
        except KeyError:
            available = ", ".join(sorted(schemas)) or "none"
            raise APIError(
                404,
                {
                    "title": "Unknown schema component",
                    "status": 404,
                    "detail": f"No schema component named {component!r}. "
                    f"Available: {available}",
                },
            ) from None

    @wagtail_tool(
        server,
        name="api_call",
        annotations=WRITE,
        description="Call a v3 operation by operation_id when no dedicated tool "
        "exists. Check api_schema for available operations. Pass path variables "
        "in `path_params`, query parameters in `query` and JSON in `body`.",
    )
    def api_call(
        operation_id: str,
        path_params: dict | None = None,
        query: dict | None = None,
        body: dict | None = None,
    ) -> dict:
        result = dispatch.call_operation(
            operation_id,
            path_params=path_params,
            query=query,
            body=body,
        )
        # Normalize 204 responses to a JSON object.
        return result or {}
