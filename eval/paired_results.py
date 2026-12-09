"""Compare complete v3+ results by ticket, with salient protocol differences."""
import argparse
from collections import Counter
import json
from pathlib import Path


def rows(paths):
    result = {}
    for path in paths:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            identity = row.get("id")
            if not identity:
                continue
            if identity in result:
                raise ValueError(f"duplicate ticket {identity}")
            result[identity] = row
    if not result:
        raise ValueError("no tickets")
    return result


def compare(left, right):
    if left.keys() != right.keys():
        raise ValueError("ticket sets differ")
    comparable = []
    for identity in sorted(left):
        a, b = left[identity], right[identity]
        if (a["kind"], a["skill"]) != (b["kind"], b["skill"]):
            raise ValueError(f"ticket classifications differ: {identity}")
        if not (a.get("infrastructure_error") or b.get("infrastructure_error")):
            comparable.append((identity, a, b))
    result = {}
    for view, key in (("first_attempt", "first_grade"), ("final", "grade")):
        value = lambda row: row.get(key, row["grade"])
        groups = {}
        for label in ("all", *sorted({f'{a["kind"]}/{a["skill"]}' for _, a, _ in comparable})):
            subset = [(i, a, b) for i, a, b in comparable if label in ("all", f'{a["kind"]}/{a["skill"]}')]
            groups[label] = {"left_pass": sum(value(a) == "pass" for _, a, _ in subset),
                             "right_pass": sum(value(b) == "pass" for _, _, b in subset),
                             "scored": len(subset),
                             "won": [i for i, a, b in subset if value(a) != "pass" and value(b) == "pass"],
                             "lost": [i for i, a, b in subset if value(a) == "pass" and value(b) != "pass"]}
        result[view] = groups
    result["unscored"] = sorted(set(left) - {i for i, _, _ in comparable})
    for label, side in (("left", left), ("right", right)):
        result[label] = {"by_kind": dict(Counter(r["kind"] for r in side.values() if r["grade"] == "pass")),
                         "recovered": [i for i, r in side.items() if r.get("first_grade") == "fail" and r["grade"] == "pass"],
                         "unchanged_repairs": sum(r.get("unchanged_repair_attempts", 0) for r in side.values()),
                         "grounded": dict(Counter(str(r["grounded_verification"]["label_correct"])
                                                  for r in side.values() if "grounded_verification" in r))}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--left", action="append", type=Path, required=True)
    parser.add_argument("--right", action="append", type=Path, required=True)
    parser.add_argument("--descriptive", action="store_true", help="Allow historical runs with missing/different protocols")
    args = parser.parse_args()
    def protocols(paths):
        documents, tickets = [], {}
        for path in paths:
            candidate = Path(str(path) + ".protocol.json")
            if not candidate.is_file():
                return None
            obj = json.loads(candidate.read_text())
            block = obj["tickets"]
            if set(block) != rows([path]).keys() or tickets.keys() & block.keys():
                raise ValueError(f"{path}: recorded ticket hashes do not match the result block")
            tickets.update(block)
            documents.append({k: v for k, v in obj.items() if k not in ("model", "tickets")})
        if any(obj != documents[0] for obj in documents):
            raise ValueError("one arm used different protocols across blocks")
        return {**documents[0], "tickets": tickets}
    try:
        a, b = protocols(args.left), protocols(args.right)
        matched = a is not None and b is not None and a == b
        if not matched and not args.descriptive:
            parser.error("missing or different protocols; use --descriptive for historical comparisons")
        output = compare(rows(args.left), rows(args.right))
        output["protocol_matched"] = matched
        output["protocol_differences"] = (sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
                                          if a is not None and b is not None else None)
        print(json.dumps(output, indent=2))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
