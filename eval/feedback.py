"""Diagnostic feedback shared by recovery training and evaluation."""
import json


def diagnostic_entries(output):
    for line in output.splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and ("diagnostics" in obj or "outcomes" in obj):
            return obj
    return {}


def recovery_feedback(report, check="", test=""):
    diagnostics = []
    for output in (check, test):
        for item in diagnostic_entries(output).get("diagnostics", []):
            location = item.get("location") or {}
            source = location.get("sourceName", item.get("source", ""))
            start = source.find("src/")
            diagnostics.append({
                "file": source[start:] if start >= 0 else source,
                "line": location.get("line", item.get("line")),
                "message": item.get("message", "")[:400],
            })
    failed = sorted(name for name, result in diagnostic_entries(test).get("outcomes", {}).items()
                    if result == "FAILED")
    evidence = {"reason": report.get("reason"), "errors": diagnostics[:4],
                "failed_scenarios": failed, "required_scenarios_missing": report.get("missing", [])}
    return ("The verifier rejected your previous answer. Repair its candidate workspace. "
            "Return only the files you need to change, preserve the ticket contract and required scenarios.\n"
            + json.dumps(evidence, sort_keys=True, ensure_ascii=False))
