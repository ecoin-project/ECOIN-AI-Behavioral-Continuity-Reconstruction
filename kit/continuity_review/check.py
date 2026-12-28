"""Run locally with a trusted absolute path to Gitleaks."""
import sys
from unittest.mock import patch
from review import Review, infer, scan

scanner = sys.argv[1]
r = Review(scanner)
args = dict(question="短いお知らせを作って", model="demo", approved={"mode":"draft"},
            destination="demo.invalid", cost_limit="demo only", draft_ready=True)
count = 0


def check(ok):
    global count
    if not ok:
        raise AssertionError("unexpected result")
    count += 1


def blocked(fn):
    try:
        fn()
    except (PermissionError, ValueError):
        check(True)
    else:
        raise AssertionError("expected refusal")


check(infer([])["tone"] == "missing")
check(infer([{"tone":"warm"}]*2)["tone"] == "warm")
check(infer([{"tone":"warm"}]*3 + [{"tone":"plain"}])["tone"] == "conflict")
blocked(lambda: r.preview(**{**args, "approved":{"mode":"conflict"}}))
blocked(lambda: r.preview(**{**args, "question":"demo"+"@example.invalid"}))
blocked(lambda: Review("/missing/scanner").preview(**args))
scan(b"synthetic clean control", scanner)
blocked(lambda: scan(("gh"+"p_"+"abcdEF12"*4+"aXz9").encode(), scanner))
p = r.preview(**args)
blocked(lambda: r.release(p))
p = r.preview(**args)
blocked(lambda: r.release(p+b" ", confirmed=True))
p = r.preview(**args)
blocked(lambda: Review(scanner).release(p, confirmed=True))
r.cancel()
blocked(lambda: r.release(p, confirmed=True))
p = r.preview(**args)
with patch("review.time.monotonic", return_value=float("inf")):
    blocked(lambda: r.release(p, confirmed=True))
p = r.preview(**args)
body = r.release(p, confirmed=True)["body"]
import json
data = json.loads(body["input"])
check(data["draft_ready"] and not data["user_confirmed_resolution"])
check(set(data) == {"draft_ready","user_confirmed_resolution","current_request","reviewed_preferences"})
blocked(lambda: r.release(p, confirmed=True))

old = r.preview(**args)
new = r.preview(**args)
blocked(lambda: r.release(old, confirmed=True))
print("Total controls", count)

from itertools import product
from review import OPTIONS
exact = abstain = wrong = 0
for values in product(*OPTIONS.values()):
    truth = dict(zip(OPTIONS, values))
    for mask in product([False, True], repeat=len(truth)):
        rows = [{k:v} for (k,v), keep in zip(truth.items(), mask) if keep]
        result = infer(rows)
        for k, v in truth.items():
            if result[k] == "missing":
                abstain += 1
            elif result[k] == v:
                exact += 1
            else:
                wrong += 1
check((exact,abstain,wrong) == (96,96,0))
print("Synthetic fields: exact, withheld, wrong", exact, abstain, wrong)
