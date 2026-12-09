"""Reduce duplicate standalone targets while retaining their diagnostic dialogues."""
import json


TARGET_PACKS = {
    "exercise-bench-transfer-entity-", "exercise-bench-transfer-rest-",
    "exercise-bench-v4-service-", "exercise-bench-entity-", "exercise-bench-rest-",
    "exercise-bench-service-",
}


def response(sample):
    return [message["content"] for message, supervised in zip(sample["messages"], sample["loss_mask"])
            if supervised and message["role"] == "assistant"]


def select(samples):
    by_id = {sample["id"]: sample for sample in samples}
    drops = []
    for sample in samples:
        identity = sample["id"]
        if sample["group"] != "one-shot-eval-protocol-bare" or not identity.startswith(tuple(TARGET_PACKS)):
            continue
        # Compound-result repairs are the newest service coverage. Their standalone
        # variants remain in the mix to protect the service token budget.
        if "-v6-" in identity:
            continue
        feedback = by_id.get(identity + "-feedback")
        if not feedback or feedback["group"] != "diagnostic-recovery":
            continue
        # Compare parsed payloads. Keep both records if the response contract differs.
        if list(map(json.loads, response(sample))) == list(map(json.loads, response(feedback))):
            drops.append({"removed": identity, "retained": feedback["id"]})
    removed = {row["removed"] for row in drops}
    return [sample for sample in samples if sample["id"] not in removed], drops
