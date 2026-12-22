"""Minimal MCP server (stdio, JSON-RPC 2.0) for TaoPreflight.

Zero dependencies. Exposes one tool, ``audit_subnet_repo``, so coding
agents (Claude Code, Cursor, Codex, ...) can preflight a subnet repo
before registration without shelling out and parsing Markdown.

Run:  python3 -m taopreflight.mcp_server
   or taopreflight-mcp   (after pip install)

The tool is read-only: it audits a local path, never writes, never
touches the network, and redacts secret values in its evidence.
"""
from __future__ import annotations

import json
import sys

from .audit import audit

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "taopreflight", "version": "1.7.0"}

TOOL = {
    "name": "audit_subnet_repo",
    "description": (
        "Audit a local Bittensor subnet repository for launch readiness. "
        "Returns a 0-100 evidence-linked score from 35 weighted checks "
        "(docs, structure, incentive/gaming safety incl. AST provenance, "
        "security/keys, reliability, developer experience). Read-only, "
        "offline, secret values redacted."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the subnet repository to audit",
            },
            "min_score": {
                "type": "number",
                "description": "Optional CI-gate threshold; result reports pass/fail against it",
            },
        },
        "required": ["path"],
    },
}


def handle(request: dict) -> dict | None:
    """Handle one JSON-RPC request. Returns None for notifications."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params") or {}

    def result(value):
        return {"jsonrpc": "2.0", "id": req_id, "result": value}

    def error(code, message):
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": code, "message": message}}

    if method == "initialize":
        return result({
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return result({})
    if method == "tools/list":
        return result({"tools": [TOOL]})
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            return error(-32602, f"unknown tool: {params.get('name')}")
        args = params.get("arguments") or {}
        path = args.get("path")
        if not path:
            return error(-32602, "missing required argument: path")
        try:
            rep = audit(path)
        except (NotADirectoryError, OSError) as exc:
            return result({
                "content": [{"type": "text", "text": f"error: {exc}"}],
                "isError": True,
            })
        payload = rep.to_dict()
        min_score = args.get("min_score")
        if min_score is not None:
            payload["min_score"] = min_score
            payload["gate_pass"] = rep.score >= float(min_score)
        summary = (
            f"TaoPreflight {rep.score:.1f}/100 grade {rep.grade} "
            f"({sum(1 for c in rep.checks if c.status == 'pass')} pass / "
            f"{sum(1 for c in rep.checks if c.status == 'warn')} warn / "
            f"{sum(1 for c in rep.checks if c.status == 'fail')} fail)"
        )
        return result({
            "content": [
                {"type": "text", "text": summary},
                {"type": "text", "text": json.dumps(payload, indent=2)},
            ],
            "isError": False,
        })
    if req_id is None:
        return None
    return error(-32601, f"method not found: {method}")


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
