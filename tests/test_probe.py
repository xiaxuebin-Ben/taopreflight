import io
import json
import unittest

from taopreflight.__main__ import main
from taopreflight.probe import probe_endpoint, render_probe_markdown

RESULTS = {
    "system_chain": "Bittensor",
    "system_health": {"peers": 42, "isSyncing": False,
                      "shouldHavePeers": True},
    "chain_getHeader": {"number": "0x955f3c", "parentHash": "0xabc123"},
}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_opener(req, timeout=None):
    method = json.loads(req.data.decode("utf-8"))["method"]
    body = json.dumps({"jsonrpc": "2.0", "id": 1,
                       "result": RESULTS[method]}).encode("utf-8")
    return FakeResponse(body)


class ProbeTests(unittest.TestCase):
    def test_probe_parses_chain_block_health(self):
        r = probe_endpoint("https://example.invalid", opener=fake_opener)
        self.assertEqual(r["chain"], "Bittensor")
        self.assertEqual(r["block"], 0x955f3c)
        self.assertEqual(r["peers"], 42)
        self.assertFalse(r["is_syncing"])
        self.assertEqual(len(r["fingerprint"]), 16)

    def test_fingerprint_changes_with_head(self):
        a = probe_endpoint("https://example.invalid", opener=fake_opener)
        old = RESULTS["chain_getHeader"]
        RESULTS["chain_getHeader"] = {"number": "0x955f3d",
                                       "parentHash": "0xdef456"}
        try:
            b = probe_endpoint("https://example.invalid", opener=fake_opener)
        finally:
            RESULTS["chain_getHeader"] = old
        self.assertNotEqual(a["fingerprint"], b["fingerprint"])

    def test_wss_endpoint_rejected_without_network(self):
        with self.assertRaises(ValueError):
            probe_endpoint("wss://example.invalid", opener=fake_opener)

    def test_rpc_error_raises(self):
        def err_opener(req, timeout=None):
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "error": {
                "code": -32601, "message": "Method not found"}}).encode()
            return FakeResponse(body)
        with self.assertRaises(ValueError):
            probe_endpoint("https://example.invalid", opener=err_opener)

    def test_markdown_states_read_only(self):
        r = probe_endpoint("https://example.invalid", opener=fake_opener)
        md = render_probe_markdown(r)
        self.assertIn("epoch fingerprint", md)
        self.assertIn("No wallet, no key, no transaction", md)

    def test_cli_unreachable_exits_2(self):
        # Port 9 (discard) on localhost: connection refused, no network.
        self.assertEqual(
            main(["probe", "--endpoint", "http://127.0.0.1:9",
                  "--timeout", "2"]), 2)


if __name__ == "__main__":
    unittest.main()
