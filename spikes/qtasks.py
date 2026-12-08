"""Synthetic background tasks with planted failure modes (Option B test). Ground-truth labels live in job.meta."""
import os, random

ATTEMPTS = {}


def charge(order):
    kind = order["kind"]
    if kind == "transient":                     # fails first time, succeeds on retry (network blip)
        key = order["id"]
        ATTEMPTS[key] = ATTEMPTS.get(key, 0) + 1
        if os.environ.get("RETRY_PHASE") != "1":
            raise ConnectionError("upstream payments API timed out")
        return "ok"
    if kind == "poison":                        # malformed payload: fails forever
        return round(order["amount"]["value"] + 0.0, 2)   # amount is a string -> TypeError on every attempt
    if kind == "regression":                    # bug introduced by deploy v2
        if order.get("deploy") == "v2":
            raise AttributeError("'NoneType' object has no attribute 'currency'")
        return "ok"
    if kind == "dependency":                    # downstream DB constraint
        raise RuntimeError("duplicate key value violates unique constraint \"payments_order_id_key\"")
    return "ok"
