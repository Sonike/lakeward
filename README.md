# Lakeward

[![CI](https://github.com/njagan04/lakeward/actions/workflows/ci.yml/badge.svg?branch=dev)](https://github.com/njagan04/lakeward/actions/workflows/ci.yml) [![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/) [![MCP](https://img.shields.io/badge/MCP-compatible-6E56CF)](https://modelcontextprotocol.io/) [![uv](https://img.shields.io/badge/packaged%20with-uv-DE5FE9)](https://docs.astral.sh/uv/) [![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Open Model Context Protocol servers that let AI assistants diagnose, repair and roll back data platform workloads, with a human approving every change.**

The servers speak standard MCP, so they work with any MCP client: Claude, GitHub Copilot in VS Code, Cursor, Windsurf, Cline, or your own agent. They use the login you already have and need no configuration to start.

## Platforms

| Platform | Server | Status | Docs |
|---|---|---|---|
| Azure Data Factory | `lakeward-adf` | Available, 67 tools | [mcp_adf/README.md](mcp_adf/README.md) |
| Databricks | `lakeward-databricks` | Next | |
| Microsoft Fabric | `lakeward-fabric` | Planned | |
| Azure Synapse | `lakeward-synapse` | Planned | |
| dbt | `lakeward-dbt` | Planned | |

Each platform is a separate server. Enable only the ones you use.

## Principles

- **Open by default.** Your own login, any workspace or factory it can reach, no setup.
- **Evidence before action.** Read run history, errors and real definitions before proposing a fix.
- **Human in the loop.** Every change carries a stated reason and needs your approval.
- **Reversible.** Every change is snapshotted first and can be undone.
- **Audited.** Every tool call is logged, without credentials.

Other MCP servers for these platforms either only read, or write without a safety net. These servers write safely: every change is reasoned, approved, snapshotted and audited. Every server follows the same [server contract](CONTRIBUTING.md#the-server-contract).

## Quick start

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/) and your platform's normal login (for Azure Data Factory: `az login`). Then add the server to your MCP client's config:

```json
{
  "mcpServers": {
    "adf": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/njagan04/lakeward", "lakeward-adf", "--read-only"]
    }
  }
}
```

Drop `--read-only` when you want the assistant to be able to apply fixes.

Where each client keeps its MCP config:

| Client | Config location |
|---|---|
| Claude Desktop | `claude_desktop_config.json` |
| Claude Code | `claude mcp add`, or `.mcp.json` in a project |
| Cursor | `~/.cursor/mcp.json` |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| Cline / Roo Code | MCP Servers panel > Configure |
| VS Code (GitHub Copilot) | `.vscode/mcp.json`, with a top-level `"servers"` key instead of `"mcpServers"` |

See each platform's README for optional settings and the full tool reference.

## Repository layout

```text
pyproject.toml   uv project, one command per platform server
mcp_adf/         Azure Data Factory server
tests/           smoke tests, no cloud access needed
```

## Development

```bash
uv sync
uv run python -m unittest discover -s tests
uv run ruff check .
```

## Roadmap

- [x] Azure Data Factory server: zero-config, per-call factory, read-only mode, packaged with uv
- [ ] Databricks server
- [ ] Microsoft Fabric, Azure Synapse and dbt servers
- [ ] PyPI release
- [ ] Optional guardrail using a local embedding model

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and the contract every platform server follows.

## Security

Report vulnerabilities through GitHub's private vulnerability reporting (Security tab > Report a vulnerability), not in public issues.

## License

[MIT](LICENSE)
