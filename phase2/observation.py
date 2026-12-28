"""Optional links from trial ratings to Atlas coordinates. No updates to the Atlas."""

from .archive import AXES
from .behavior import coordinate
from .evaluation import FLAGS, SCORES, score


def observations(key, ballot, plan):
    score(key, ballot)
    rows = []
    for cell in plan["cells"]:
        value = cell["id"]
        if (
            not isinstance(value, str)
            or len(value) != 6
            or not value.isascii()
            or not value.isdigit()
        ):
            raise ValueError("supply a six-digit coordinate")
        point = coordinate(int(value), AXES)
        metric = point["metric"]
        if point["status"] == "reserved" or metric not in SCORES:
            raise ValueError("reserved or unavailable instrument")
        matches = 0
        for row in ballot:
            ref = key[row["alias"]]
            if ref["case"] not in cell["cases"] or point["condition"] != ref["condition"]:
                continue
            matches += 1
            rows.append(
                dict(
                    coordinate=value,
                    interpretation="hypothesis",
                    trial=ref["case"],
                    condition=ref["condition"],
                    arm=ref["arm"],
                    repeat=ref["repeat"],
                    alias=row["alias"],
                    metric=metric,
                    score=row[metric],
                    measurement="observed_rating" if row[metric] is not None else "unmeasured",
                    reason=row["missing"].get(metric),
                    rater=plan["rater"],
                    role=plan["role"],
                    flags={k: row[k] for k in FLAGS},
                )
            )
        if not matches:
            raise ValueError("no matching trial")
    if not rows or plan["role"] not in ("owner", "other") or not plan["rater"]:
        raise ValueError("missing rater, role or cases")
    return rows
