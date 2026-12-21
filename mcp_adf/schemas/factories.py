from mcp.types import Tool, ToolAnnotations

TOOLS = [
    Tool(
        name="list_factories",
        description=(
            "List every Azure Data Factory the user's Azure login can access: factory_name, "
            "resource_group, subscription_id, location. Call this first when the user has not "
            "named a factory; then pass factory_name to the other tools."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "subscription_id": {
                    "type": "string",
                    "description": "Limit the search to one subscription. Omit to search all.",
                },
            },
            "required": [],
        },
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True),
    ),
]
