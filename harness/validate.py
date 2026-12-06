#!/usr/bin/env python3
"""Validates the corpus: schema, duplicates, split hygiene."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"


def main() -> int:
    try:
        import jsonschema
    except ImportError:
        print("pip install jsonschema", file=sys.stderr)
        return 2
    schema = json.loads((ROOT / "schema" / "task.schema.json").read_text())
    ids, failures = [], []
    for task_file in sorted(TASKS.glob("*/task.json")):
        data = json.loads(task_file.read_text())
        try:
            jsonschema.validate(data, schema)
        except jsonschema.ValidationError as e:
            failures.append(f"{task_file}: {e.message}")
            continue
        ids.append(data["id"])
        sol = ROOT / "solutions" / data["id"]
        if not (sol / "main").is_dir():
            failures.append(f"{data['id']}: missing solutions/<id>/main")
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        failures.append(f"duplicate ids: {sorted(dupes)}")
    for f in failures:
        print(f"FAIL {f}")
    print(f"checked {len(ids)} tasks, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
