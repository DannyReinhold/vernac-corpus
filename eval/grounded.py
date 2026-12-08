"""Verification with explicit, machine-checkable source attribution."""
import json

from feedback import diagnostic_entries


def observations(check_exit, check, test_exit, test):
    if check_exit == 0 and test_exit == 0:
        results = diagnostic_entries(test).get("outcomes") or {}
        if results and all(status == "PASSED" for status in results.values()):
            return {"verdict": "valid", "passed_scenarios": sorted(results)}
    diagnostics = []
    for output in (check, test):
        for item in diagnostic_entries(output).get("diagnostics", []):
            location = item.get("location") or {}
            source = location.get("sourceName", item.get("source", ""))
            start = source.find("src/")
            diagnostics.append({
                "path": source[start:] if start >= 0 else source,
                "line": location.get("line", item.get("line")),
                "code": item.get("code"),
                "message": item.get("message", ""),
            })
    if not diagnostics:
        raise ValueError("No structured daemon evidence for verification")
    return {"verdict": "invalid", "diagnostics": diagnostics}


def prompt_with_evidence(prompt, observed):
    # The model receives observations, not the oracle's verdict field.
    public = {key: value for key, value in observed.items() if key != "verdict"}
    return (prompt + "\n\nIndependent Vernac daemon evidence:\n"
            + json.dumps(public, ensure_ascii=False, sort_keys=True)
            + "\nFor invalid, also return evidence with path, line and code for an actual diagnostic. "
              "Explain the cause in root_cause.")


def score(answer, observed):
    if not isinstance(answer, dict):
        return {"label_correct": False, "location_correct": False if observed["verdict"] == "invalid" else None}
    label_correct = answer.get("verdict") == observed["verdict"]
    if observed["verdict"] == "valid":
        return {"label_correct": label_correct, "location_correct": None}
    evidence = answer.get("evidence")
    locations = [{key: row[key] for key in ("path", "line", "code")} for row in observed["diagnostics"]]
    return {"label_correct": label_correct,
            "location_correct": label_correct and isinstance(evidence, dict) and evidence in locations,
            "root_cause": answer.get("root_cause")}
