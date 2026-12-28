"""Filtered, descriptive statistics. Text never enters the mobile summary."""

import json
from collections import Counter, defaultdict

from .archive import AXES, audit, pack
from .behavior import vocabulary


def where(opts):
    clauses = []
    values = []
    for k in ("model", "owner", "env", "source", "state", "topic", "tid", "cid", "material"):
        if opts.get(k, "") != "":
            clauses.append(k + "=?")
            values.append(int(opts[k]) if k in ("tid", "material") else opts[k])
    for k, op in [("start", ">="), ("end", "<=")]:
        if opts.get(k):
            clauses.append("day" + op + "?")
            values.append(opts[k])
    if opts.get("search"):
        clauses.append("instr(lower(q||char(10)||a||char(10)||title),lower(?))>0")
        values.append(opts["search"])
    if opts.get("branch") != "all":
        clauses.append("selected=1" if opts.get("branch") != "other" else "selected=0")
    if opts.get("duplicates") != "all":
        clauses.append("repeat_of IS NULL")
    return " WHERE " + " AND ".join(clauses or ["1"]), values


def choices(db):
    fields = ["model", "source", "owner", "env", "state", "topic"]
    return dict(
        axes=AXES,
        audit=audit(db),
        options={
            k: [
                r[0]
                for r in db.execute("SELECT DISTINCT " + k + " FROM samples ORDER BY 1 LIMIT 1000")
            ]
            for k in fields
        },
    )


def group(r):
    return pack([r["owner"], r["source"], r["model"], r["env"]])


def stats(db, opts, words=False):
    sql, args = where(opts)
    groups = {}
    strata = defaultdict(lambda: defaultdict(Counter))
    count = 0
    for r in db.execute("SELECT * FROM samples" + sql, args):
        count += 1
        key = group(r)
        if key not in groups:
            groups[key] = dict(
                n=0,
                total=Counter(),
                denom=Counter(),
                states=Counter(),
                actions=Counter(),
                transitions=Counter(),
                changes=Counter(),
                timeline=Counter(),
                trend={},
                memory=Counter(),
                map=Counter(),
                words=Counter(),
                by_state=Counter(),
                by_transition=Counter(),
                shifts={},
            )
        g = groups[key]
        g["n"] += 1
        scores = json.loads(r["scores"])
        s = r["state"]
        for k, v in scores.items():
            if type(v) in (int, float):
                g["total"][k] += v
                g["denom"][k] += 1
        g["states"][s] += 1
        action = scores["action"]
        g["actions"][action] += 1
        g["by_state"][s + " → " + action] += 1
        if r["previous"]:
            edge = r["previous"] + " → " + s
            g["transitions"][edge] += 1
            if "length_delta" in scores:
                g["shifts"].setdefault(edge, Counter()).update(
                    n=1,
                    length=scores["length_delta"],
                    question=scores["question_delta"],
                    initiative=scores["initiative_delta"],
                    switched=scores.get("model_change") or 0,
                    known=int(scores.get("model_change") is not None),
                )
            g["changes"][r["prev_action"] + " → " + action] += 1
            g["by_transition"][edge + " ／ " + action] += 1
        month = (r["day"] or "時刻不明")[:7]
        g["timeline"][month] += 1
        g["trend"].setdefault(month, Counter()).update(
            {k: scores[k] for k in ("length", "question", "initiative", "repair", "warm", "memory")}
        )
        g["memory"][
            ("参照あり" if r["material"] else "参照なし")
            + " → "
            + ("言及あり" if scores["memory"] else "言及なし")
        ] += 1
        for c, k in [
            ("C04", "memory"),
            ("C06", "warm"),
            ("C08", "humor"),
            ("C14", "repair"),
            ("C16", "initiative"),
        ]:
            if scores[k]:
                g["map"][s + "|" + c] += 1
        if words:
            g["words"].update(vocabulary(r["a"]))
            if len(g["words"]) > 10000:
                g["words"] = Counter(dict(g["words"].most_common(3000)))
        # Explicitly block cross-owner comparisons. Environment/time can be fixed or relaxed.
        stratum = (
            r["owner"],
            s,
            r["topic"],
            r["material"],
            min(3, r["depth"]),
            r["env"] if opts.get("fix_env") else None,
            month if opts.get("fix_time") else None,
            r["question_hash"] if opts.get("exact") else None,
        )
        block = strata[stratum][key]
        block.update(
            n=1,
            **{
                k: scores[k]
                for k in ("length", "question", "initiative", "repair", "warm", "memory")
            },
        )
    for g in groups.values():
        g["words"] = dict(g["words"].most_common(20))
        g["mean"] = {k: round(v / g["denom"][k], 4) for k, v in g.pop("total").items()}
    keys = sorted(groups)
    comparisons = []
    selected = opts.get("left")
    for i, a in enumerate(keys):
        if selected and selected != a:
            continue
        for b in keys if selected else keys[i + 1 :]:
            if a == b or len(comparisons) >= 100 or (opts.get("right") and b != opts["right"]):
                continue
            matched = 0
            delta = Counter()
            for bucket in strata.values():
                if a in bucket and b in bucket:
                    left_block, r = bucket[a], bucket[b]
                    w = min(left_block["n"], r["n"])
                    matched += w
                    for k in left_block:
                        if k != "n":
                            delta[k] += w * (r[k] / r["n"] - left_block[k] / left_block["n"])
            comparisons.append(
                dict(
                    left=a,
                    right=b,
                    matched=matched,
                    omitted=[groups[a]["n"] - matched, groups[b]["n"] - matched],
                    delta={k: round(v / matched, 4) for k, v in delta.items()},
                )
            )
    comparisons.sort(key=lambda x: -x["matched"])
    return dict(groups=groups, count=count, comparisons=comparisons)


def page(db, opts):
    sql, args = where(opts)
    offset = max(int(opts.get("offset", 0)), 0)
    rows = db.execute(
        "SELECT id,tid,title,cid,source,model,day,state,topic,selected,repeat_of,material,issues,"
        + "substr(q,1,500) q,substr(a,1,800) a,scores FROM samples"
        + sql
        + " ORDER BY ts DESC,id DESC LIMIT 30 OFFSET ?",
        args + [offset],
    )
    return [dict(r) for r in rows]


def thread(db, opts):
    tid = int(opts["tid"])
    start = max(0, int(opts.get("offset", 0)))
    return [
        dict(r)
        for r in db.execute(
            "SELECT * FROM nodes WHERE tid=? ORDER BY depth,ts,nid LIMIT 50 OFFSET ?", (tid, start)
        )
    ]


def browse(db, opts):
    params = []
    filters = []
    for k in ("role", "tid", "selected"):
        if opts.get(k, "") != "":
            filters.append("n." + k + "=?")
            params.append(opts[k])
    if opts.get("text"):
        filters.append(
            "instr(lower(n.body||char(10)||n.refs||char(10)||t.title||char(10)||t.cid),lower(?))>0"
        )
        params.append(opts["text"])
    if opts.get("flagged"):
        filters.append("t.issues!=''")
    if opts.get("ref"):
        filters.append("n.refs!='{}'")
    return [
        dict(r)
        for r in db.execute(
            "SELECT t.title,t.cid,t.issues,n.* FROM nodes n JOIN threads t USING(tid) WHERE "
            + " AND ".join(filters or ["1"])
            + " ORDER BY n.tid,n.rowid LIMIT 50 OFFSET ?",
            params + [max(0, int(opts.get("offset", 0)))],
        )
    ]


def contrast(db, opts, factor, left, right):
    """Vary one recorded factor only. Exact matching on all remaining fields."""
    fields = ["source", "owner", "env", "model", "state", "topic", "material"]
    if factor not in fields or left == right or not left or not right:
        raise ValueError("choose a single factor and distinct levels")
    if factor == "model" and "UNKNOWN" in (left, right):
        raise ValueError("missing model label")
    sql, values = where(opts)
    metrics = [
        "length",
        "question",
        "warm",
        "repair",
        "memory",
        "initiative",
        "counter",
        "suggest",
        "humor",
    ]
    blocks = defaultdict(lambda: defaultdict(Counter))
    sizes = Counter()
    for r in db.execute("SELECT * FROM samples" + sql, values):
        side = str(r[factor])
        if side not in (left, right):
            continue
        sizes[side] += 1
        if (
            r["model"] == "UNKNOWN"
            or not r["day"]
            or not r["owner"]
            or not r["env"]
            or r["env"] == "UNKNOWN"
        ):
            continue
        key = tuple(r[k] for k in fields if k != factor) + (
            min(3, r["depth"]),
            r["day"][:7],
            r["previous"],
        )
        if opts.get("exact"):
            key += (r["question_hash"],)
        m = json.loads(r["scores"])
        blocks[key][side].update(n=1, **{k: m[k] for k in metrics})
    diff = Counter()
    weight = common = 0
    for b in blocks.values():
        if len(b) < 2:
            continue
        common += 1
        left_block, r = b[left], b[right]
        w = min(left_block["n"], r["n"])
        weight += w
        for k in metrics:
            diff[k] += w * (r[k] / r["n"] - left_block[k] / left_block["n"])
    return dict(
        factor=factor,
        left=left,
        right=right,
        matched_weight=weight,
        common_strata=common,
        excluded=[sizes[left] - weight, sizes[right] - weight],
        right_minus_left={k: round(diff[k] / weight, 5) if weight else None for k in metrics},
    )
