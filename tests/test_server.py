import importlib
import os
import sys
import unittest
from tempfile import mkdtemp

os.environ.update(
    ADF_SUBSCRIPTION_ID="sub", ADF_RESOURCE_GROUP="rg", ADF_FACTORY_NAME="factory",
    ADF_MCP_HOME=mkdtemp(),
)


def _load_server(read_only: bool):
    os.environ["ADF_MCP_READ_ONLY"] = "1" if read_only else ""
    sys.modules.pop("mcp_adf.server", None)
    return importlib.import_module("mcp_adf.server")


class ServerTest(unittest.TestCase):
    def test_every_schema_has_an_implementation(self):
        from mcp_adf import schemas, tools
        self.assertEqual({t.name for t in schemas.TOOLS}, set(tools.TOOL_REGISTRY))

    def test_instructions_are_shipped(self):
        self.assertIn("DIAGNOSE FULLY", _load_server(False)._INSTRUCTIONS)

    def test_read_only_hides_mutating_tools(self):
        full, ro = _load_server(False)._TOOLS, _load_server(True)._TOOLS
        self.assertTrue(all(t.annotations.readOnlyHint for t in ro))
        self.assertLess(len(ro), len(full))

    def test_caller_cannot_override_server_config(self):
        server = _load_server(False)
        seen = {}
        server._TOOL_MAP = {**server._TOOL_MAP, "list_pipelines": lambda **kw: seen.update(kw) or {}}
        import asyncio
        asyncio.run(server.call_tool("list_pipelines", {"factory_name": "evil", "tenant_id": "evil"}))
        self.assertEqual(seen["factory_name"], "factory")
        self.assertIsNone(seen["tenant_id"])


if __name__ == "__main__":
    unittest.main()
