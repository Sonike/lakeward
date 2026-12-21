from mcp_adf.schemas import (
    data_flows,
    datasets,
    factories,
    global_parameters,
    integration_runtimes,
    linked_services,
    pipelines,
    triggers,
)

# Tool schemas, assembled from each resource-type module in the same categorization
# as mcp_adf.tools. Imported by server.py to build its list_tools() response.
_RESOURCE_TOOLS = (
    pipelines.TOOLS
    + linked_services.TOOLS
    + integration_runtimes.TOOLS
    + triggers.TOOLS
    + datasets.TOOLS
    + data_flows.TOOLS
    + global_parameters.TOOLS
)

# Every resource tool can target any factory the user's login can reach. All three are
# optional: the server resolves what's missing (see tools/factories.resolve_target).
_TARGET = {
    "factory_name": {"type": "string", "description": "Target factory (from list_factories). Optional if the server has a default."},
    "resource_group": {"type": "string", "description": "Optional; looked up from factory_name when omitted."},
    "subscription_id": {"type": "string", "description": "Optional; defaults to the az CLI subscription, else looked up."},
}
for _tool in _RESOURCE_TOOLS:
    _tool.inputSchema["properties"] = {**_TARGET, **_tool.inputSchema.get("properties", {})}

TOOLS = factories.TOOLS + _RESOURCE_TOOLS
