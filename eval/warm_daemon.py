"""One real ScenarioCli MCP process per ticket."""
import json
import queue
import subprocess
from threading import Thread


class WarmDaemon:
    def __init__(self, argv, workspace, timeout=240):
        self.argv = [arg.replace("{ws}", workspace) for arg in argv]
        self.timeout = timeout
        self.sequence = 0
        self.lines = queue.Queue()

    def __enter__(self):
        self.process = subprocess.Popen(
            self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1
        )
        Thread(target=self._read, daemon=True).start()
        try:
            self.call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                     "clientInfo": {"name": "vernac-acceptance", "version": "1"}})
            self.send({"method": "notifications/initialized"})
        except Exception:
            self.__exit__(None, None, None)
            raise
        return self

    def _read(self):
        for line in self.process.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def send(self, payload):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **payload}) + "\n")
        self.process.stdin.flush()

    def call(self, method, params):
        self.sequence += 1
        self.send({"id": self.sequence, "method": method, "params": params})
        try:
            line = self.lines.get(timeout=self.timeout)
        except queue.Empty as exc:
            raise TimeoutError(f"Vernac MCP timed out during {method}") from exc
        if line is None:
            raise RuntimeError(f"Vernac MCP closed during {method}")
        response = json.loads(line)
        if response.get("id") != self.sequence or "error" in response:
            raise RuntimeError(f"Unexpected Vernac MCP response: {response}")
        return response["result"]

    def tool(self, name, args):
        result = self.call("tools/call", {"name": name, "arguments": args})
        if "structuredContent" in result:
            detail = result["structuredContent"]
            if isinstance(detail.get("details"), list) and "diagnostics" not in detail:
                detail = {**detail, "diagnostics": detail["details"]}
            return detail
        if result.get("isError") and result.get("content"):
            for block in result["content"]:
                try:
                    detail = json.loads(block.get("text", ""))
                except ValueError:
                    continue
                if isinstance(detail, dict) and (detail.get("diagnostics") or detail.get("details")):
                    if "details" in detail and "diagnostics" not in detail:
                        detail["diagnostics"] = detail["details"]
                    return detail
        raise RuntimeError(f"{name}: {result}")

    def check(self):
        result = self.tool("check_shared_saved", {})
        return (0 if result["valid"] else 1), json.dumps(result)

    def test(self):
        # A complete acceptance score must not omit unaffected scenarios.
        result = self.tool("test_shared_affected", {"opaqueChange": True})
        outcomes = result.get("outcomes") or {}
        return (0 if outcomes and all(v == "PASSED" for v in outcomes.values()) else 1), json.dumps(result)

    def __exit__(self, *exc):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
