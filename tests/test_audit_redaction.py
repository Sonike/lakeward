"""The audit log must never hold a secret, whatever a tool was called with."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mcp_adf import audit

ARGS = {
    "factory_name": "f1",
    "linked_service_name": "sql",
    "reason": "rotate host",
    "definition": {
        "type": "AzureSqlDatabase",
        "typeProperties": {
            "connectionString": "Server=tcp:x;User ID=u;Password=Hunter2;",
            "password": {"type": "SecureString", "value": "Hunter2"},
            "servicePrincipalKey": {"type": "AzureKeyVaultSecret", "secretName": "spkey"},
            "server": "x.database.windows.net",
        },
    },
}


class AuditRedactionTest(unittest.TestCase):
    def test_secrets_never_reach_disk(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(audit, "_LOG_DIR", Path(tmp)):
            audit.log_call("update_linked_service_definition", ARGS, mutating=True,
                           duration_ms=1.0, result={"definition": ARGS["definition"]})
            text = next(Path(tmp).rglob("audit.jsonl")).read_text(encoding="utf-8")
        self.assertNotIn("Hunter2", text)
        entry = json.loads(text)
        props = entry["arguments"]["definition"]["typeProperties"]
        self.assertEqual(props["connectionString"], audit.REDACTED)
        self.assertEqual(props["server"], "x.database.windows.net")  # non-secrets kept
        self.assertEqual(entry["arguments"]["reason"], "rotate host")

    def test_caller_dict_is_not_changed(self):
        audit.redact(ARGS)
        self.assertEqual(ARGS["definition"]["typeProperties"]["password"]["value"], "Hunter2")


if __name__ == "__main__":
    unittest.main()
