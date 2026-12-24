"""Optional read-only endpoint probe: `taopreflight probe`.

This is the only network code in TaoPreflight, and it runs only when the
user types the `probe` subcommand. The repo audit and the weights gate
never touch the network. The probe sends three read-only JSON-RPC calls
(system_chain, system_health, chain_getHeader) to a public Subtensor
endpoint: no wallet, no key, no signed transaction, nothing about the
user's repo leaves the machine. It answers one narrow question before
launch: is the endpoint my validator will talk to alive, which chain is
it, and how fresh is its head block? The fingerprint (endpoint + chain +
head hash) lets a team pin "the chain state we preflighted against" in a
launch ticket and diff it later.
"""
import hashlib
import json
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = "https://entrypoint-finney.opentensor.ai"
_METHODS = ("system_chain", "system_health", "chain_getHeader")


def _rpc(endpoint, method, timeout, opener=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": []}).encode("utf-8")
    req = urllib.request.Request(
        endpoint, data=body,
        headers={"Content-Type": "application/json",
                 "User-Agent": "taopreflight-probe"})
    open_fn = opener or urllib.request.urlopen
    with open_fn(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if "error" in payload:
        raise ValueError(f"{method}: {payload['error']}")
    return payload.get("result")


def probe_endpoint(endpoint=DEFAULT_ENDPOINT, timeout=10.0, opener=None):
    """Return a dict describing the endpoint. Raises OSError/ValueError
    when the endpoint cannot be read; callers turn that into exit 2."""
    if not endpoint.startswith(("https://", "http://")):
        raise ValueError("endpoint must be an http(s) JSON-RPC URL "
                         "(wss:// endpoints are not probed)")
    chain = _rpc(endpoint, "system_chain", timeout, opener)
    health = _rpc(endpoint, "system_health", timeout, opener) or {}
    header = _rpc(endpoint, "chain_getHeader", timeout, opener) or {}
    number = header.get("number")
    block = int(number, 16) if isinstance(number, str) else number
    parent = header.get("parentHash", "")
    fingerprint = hashlib.sha256(
        f"{endpoint}|{chain}|{block}|{parent}".encode("utf-8")
    ).hexdigest()[:16]
    return {
        "endpoint": endpoint,
        "chain": chain,
        "block": block,
        "parent_hash": parent,
        "peers": health.get("peers"),
        "is_syncing": health.get("isSyncing"),
        "should_have_peers": health.get("shouldHavePeers"),
        "fingerprint": fingerprint,
    }


def render_probe_markdown(result):
    syncing = result["is_syncing"]
    verdict = ("syncing — head may lag; re-probe before launch"
               if syncing else "in sync")
    return "\n".join([
        f"# TaoPreflight probe — {result['endpoint']}",
        "",
        f"- chain: {result['chain']}",
        f"- head block: {result['block']}",
        f"- peers: {result['peers']} · {verdict}",
        f"- epoch fingerprint: `{result['fingerprint']}` "
        "(endpoint + chain + head; pin it in the launch ticket, "
        "re-probe to diff)",
        "",
        "Read-only JSON-RPC (system_chain, system_health, "
        "chain_getHeader). No wallet, no key, no transaction. "
        "The repo audit itself stays offline; this probe runs only "
        "when you ask for it.",
        "",
    ])
