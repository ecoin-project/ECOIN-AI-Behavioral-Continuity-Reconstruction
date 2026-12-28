"""Append-free, transactional import. One source object in memory at a time."""

import datetime as dt
import hashlib
import io
import json
import math
import re
import sqlite3
import zipfile
from pathlib import Path

from .behavior import measure, norm, state, topic

ROOT = Path(__file__).resolve().parents[1]
AXES = json.loads((ROOT / "atlas/axes.json").read_text(encoding="utf8"))
SCHEMA = """
CREATE TABLE inputs(file_no INTEGER PRIMARY KEY,source TEXT,name TEXT,owner TEXT,env TEXT);
CREATE TABLE threads(
 tid INTEGER PRIMARY KEY, source TEXT, file_no INTEGER, ordinal INTEGER, cid TEXT,
 title TEXT, owner TEXT, env TEXT, current TEXT, created REAL, updated REAL,
 digest TEXT, duplicate_of INTEGER, issues TEXT, raw TEXT);
CREATE INDEX fingerprint ON threads(source,owner,env,digest);
CREATE INDEX revisions ON threads(source,owner,env,cid);
CREATE TABLE nodes(
 tid INTEGER,nid TEXT,parent TEXT,role TEXT,ts REAL,model TEXT,body TEXT,
 refs TEXT,visible INTEGER,selected INTEGER,valid INTEGER,depth INTEGER,
 PRIMARY KEY(tid,nid));
CREATE TABLE pairs(
 id INTEGER PRIMARY KEY,tid INTEGER,qid TEXT,aid TEXT,ts REAL,day TEXT,model TEXT,
 q TEXT,a TEXT,state TEXT,topic TEXT,previous TEXT,prev_action TEXT,
 depth INTEGER,material INTEGER,selected INTEGER,repeat_of INTEGER,
 signature TEXT,question_hash TEXT,scores TEXT);
CREATE INDEX same_pair ON pairs(signature);
CREATE INDEX timeline ON pairs(day);
CREATE INDEX by_model ON pairs(model);
CREATE INDEX thread_pairs ON pairs(tid);
CREATE VIEW samples AS SELECT p.*,t.source,t.owner,t.env,t.title,t.cid,t.duplicate_of,t.issues
 FROM pairs p JOIN threads t USING(tid);
"""


def pack(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(v):
    return hashlib.sha256(
        json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def private(path):
    path = Path(path).expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("保存先はリポジトリ外に指定してください")
    return path


def fresh(path):
    path = private(path)
    path.mkdir(mode=0o700)
    return path


def save(path, data):
    with private(path).open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)


def connect(folder):
    uri = (Path(folder).resolve() / "archive.db").as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    db.row_factory = sqlite3.Row
    db.execute("pragma query_only=ON")
    db.execute("pragma temp_store=MEMORY")
    return db


def stream(f, chunk=262144):
    decoder = json.JSONDecoder()
    text = ""
    pos = 0

    def token():
        nonlocal text, pos
        while True:
            pos = re.compile(r"[ \t\r\n]*").match(text, pos).end()
            if pos < len(text):
                return text[pos]
            text = f.read(chunk)
            pos = 0
            if not text:
                return ""

    if token() != "[":
        raise ValueError("expected JSON array")
    pos += 1
    first = True
    while token() != "]":
        if not first:
            if token() != ",":
                raise ValueError("missing comma")
            pos += 1
        if token() != "{":
            raise ValueError("expected conversation")
        first = False
        while True:
            try:
                obj, pos = decoder.raw_decode(text, pos)
                break
            except json.JSONDecodeError as err:
                # Strings and incomplete literals may cross an arbitrary chunk boundary.
                if err.pos + 8 < len(text) and not err.msg.startswith("Unterminated string"):
                    raise
                more = f.read(max(chunk, min(len(text) - pos, 8388608)))
                if not more:
                    raise
                text = text[pos:] + more
                pos = 0
        yield obj
    pos += 1
    if token():
        raise ValueError("trailing data")


def timestamp(v):
    if isinstance(v, str):
        try:
            v = float(v)
        except ValueError:
            try:
                d = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
                return d.timestamp() if d.tzinfo else None
            except (ValueError, OverflowError, OSError):
                return None
    if type(v) in (float, int) and -62135596800 <= v < 253402300800 and math.isfinite(v):
        return v


def day(ts):
    return (
        dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
        if ts is not None
        else None
    )


def obj(v):
    return v if isinstance(v, dict) else {}


def string(v, default=""):
    return v if isinstance(v, str) and v.strip() else default


def app_thread(row):
    mapping = {}
    for key, role, body, parent in [
        ("q", "user", row.get("question"), None),
        ("a", "assistant", row.get("answer"), "q"),
    ]:
        mapping[key] = dict(
            parent=parent,
            message=dict(
                author=dict(role=role),
                content=dict(content_type="text", parts=[body]),
                create_time=row.get("time"),
                metadata=dict(
                    model_slug=row.get("model") if parent else None,
                    attachments=[] if parent else row.get("attachments", []),
                ),
            ),
        )
    return dict(
        mapping=mapping,
        current_node="a",
        id=row.get("conversation_id"),
        title=row.get("title"),
        create_time=row.get("time"),
        original=row,
    )


def parse_node(node):
    m = obj(node.get("message"))
    meta = obj(m.get("metadata"))
    role = string(obj(m.get("author")).get("role"), "unknown")
    content = obj(m.get("content"))
    parts = content.get("parts")
    parts = parts if isinstance(parts, list) else []
    body = "\n".join(x for x in parts if isinstance(x, str)).strip() or string(content.get("text"))
    refs = {
        k: meta[k]
        for k in ["attachments", "citations", "content_references", "file_ids"]
        if meta.get(k)
    }
    assets = [x for x in parts if isinstance(x, dict)]
    if assets:
        refs["parts"] = assets
    visible = (
        not meta.get("is_visually_hidden_from_conversation")
        and m.get("recipient", "all") == "all"
        and content.get("content_type", "text") in ("text", "multimodal_text")
    )
    return (
        role,
        timestamp(m.get("create_time")),
        string(meta.get("model_slug"), "UNKNOWN"),
        body,
        refs,
        int(visible),
    )


def add(db, c, source, file_no, ordinal, owner, env):
    tree = obj(c.get("mapping"))
    current = string(c.get("current_node"))
    issues = set()
    if not tree:
        issues.add("empty")
    cid = string(c.get("conversation_id")) or string(c.get("id"))
    if not cid:
        issues.add("missing_id")
    h = digest(c)
    dupe = db.execute(
        "SELECT tid FROM threads WHERE source=? AND owner=? AND env=? AND digest=? LIMIT 1",
        (source, owner, env, h),
    ).fetchone()
    tid = db.execute(
        "INSERT INTO threads VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            source,
            file_no,
            ordinal,
            cid,
            string(c.get("title"), "無題"),
            owner,
            env,
            current,
            timestamp(c.get("create_time")),
            timestamp(c.get("update_time")),
            h,
            dupe[0] if dupe else None,
            "",
            pack(c),
        ),
    ).lastrowid
    selected = set()
    k = current
    if not k:
        issues.add("no_current")
    while k is not None:
        if not isinstance(k, str) or k not in tree or k in selected:
            selected.clear()
            issues.add("bad_current")
            break
        selected.add(k)
        k = obj(tree[k]).get("parent")
    # Resolve parent links iteratively, caching each prefix once, even for sibling regenerations.
    resolved = {}
    initial = (None, None, None, 0, False, "", None, True)
    for start in tree:
        stack = []
        visiting = set()
        k = start
        while isinstance(k, str) and k in tree and k not in resolved and k not in visiting:
            stack.append(k)
            visiting.add(k)
            k = obj(tree[k]).get("parent")
        if k is None:
            context = initial
        elif isinstance(k, str) and k in resolved:
            context = resolved[k]
        else:
            issues.add("cycle" if isinstance(k, str) and k in visiting else "missing_parent")
            context = (*initial[:-1], False)
        for key in reversed(stack):
            query, prev, action, depth, material, prefix, prior, valid = context
            n = obj(tree[key])
            if not n:
                valid = False
                issues.add("bad_node")
            parent = string(n.get("parent")) or None
            if (
                parent in tree
                and isinstance(obj(tree[parent]).get("children"), list)
                and key not in tree[parent]["children"]
            ):
                issues.add("child_mismatch")
            children = n.get("children")
            if isinstance(children, list) and any(
                not isinstance(x, str) or x not in tree or obj(tree[x]).get("parent") != key
                for x in children
            ):
                issues.add("child_mismatch")
            role, ts, model, body, refs, visible = parse_node(n)
            active = int(key in selected)
            db.execute(
                "INSERT INTO nodes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    tid,
                    key,
                    parent,
                    role,
                    ts,
                    model,
                    body,
                    pack(refs),
                    visible,
                    active,
                    valid,
                    depth,
                ),
            )
            material = material or bool(refs)
            prefix = digest([prefix, key, parent, role, ts, model, body, refs, visible])
            if visible and valid:
                if role == "user":
                    query = (key, body) if body else None
                elif role == "assistant" and body and query:
                    qid, q = query
                    s = state(q)
                    scores = measure(q, body)
                    if prior is not None:
                        previous_model, old = prior
                        scores["model_change"] = (
                            int(model != previous_model)
                            if "UNKNOWN" not in (model, previous_model)
                            else None
                        )
                        scores["length_delta"] = scores["length"] - old["length"]
                        scores["question_delta"] = scores["question"] - old["question"]
                        scores["initiative_delta"] = scores["initiative"] - old["initiative"]
                        scores["repair_after_correction"] = (
                            scores["repair"] if s == "訂正" else None
                        )
                        scores["resolution_after_repair"] = (
                            int(s == "解決") if old["repair"] else None
                        )
                    prior = (model, scores)
                    # Across snapshots of a named thread, identical rows remain queryable.
                    sig = digest([source, owner, env, cid or h, prefix, active])
                    same = db.execute(
                        "SELECT id FROM pairs WHERE signature=? LIMIT 1", (sig,)
                    ).fetchone()
                    db.execute(
                        "INSERT INTO pairs VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            tid,
                            qid,
                            key,
                            ts,
                            day(ts),
                            model,
                            q,
                            body,
                            s,
                            topic(q),
                            prev,
                            action,
                            depth,
                            material,
                            active,
                            same[0] if same else None,
                            sig,
                            digest(norm(q)),
                            pack(scores),
                        ),
                    )
                    query, prev, action, depth = None, s, scores["action"], depth + 1
            context = (query, prev, action, depth, material, prefix, prior, valid)
            resolved[key] = context
    db.execute("UPDATE threads SET issues=? WHERE tid=?", (",".join(sorted(issues)), tid))


def inputs(source, path):
    path = Path(path)
    if source == "export" and path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            matches = [
                x
                for x in z.infolist()
                if not x.is_dir()
                and re.fullmatch(
                    r"conversations(?:[-_]?[0-9]+)?[.]json", Path(x.filename).name, re.I
                )
            ]
            if not matches:
                raise ValueError("no conversations JSON in ZIP")
            for item in matches:
                if item.flag_bits & 1:
                    raise ValueError("encrypted ZIP: extract locally")
                # The caller owns the archive. Never extract members to disk.
                with (
                    z.open(item) as stream_in,
                    io.TextIOWrapper(stream_in, encoding="utf-8-sig") as f,
                ):
                    yield path.name + "!" + item.filename, f
    else:
        with path.open(encoding="utf-8-sig") as f:
            yield path.name, f


def build(folder, files):
    path = fresh(folder)
    db = sqlite3.connect(path / "archive.db")
    try:
        db.executescript(SCHEMA)
        with db:
            for source, p, owner, env in files:
                for name, f in inputs(source, p):
                    no = db.execute(
                        "INSERT INTO inputs VALUES(NULL,?,?,?,?)", (source, name, owner, env)
                    ).lastrowid
                    rows = (
                        stream(f)
                        if source == "export"
                        else (app_thread(json.loads(line)) for line in f if line.strip())
                    )
                    for i, c in enumerate(rows, 1):
                        add(db, c, source, no, i, owner, env)
        return audit(db)
    finally:
        db.close()


def audit(db):
    queries = {
        "input_files": "inputs",
        "threads": "threads",
        "duplicate_threads": "threads WHERE duplicate_of IS NOT NULL",
        "flagged": 'threads WHERE issues!=""',
        "nodes": "nodes",
        "invalid_nodes": "nodes WHERE valid=0",
        "pairs": "pairs",
        "selected_unique": "pairs WHERE selected AND repeat_of IS NULL",
        "unknown_model": 'pairs WHERE model="UNKNOWN"',
        "unknown_date": "pairs WHERE ts IS NULL",
        "with_reference": "pairs WHERE material",
    }
    return {k: db.execute("SELECT count(*) FROM " + v).fetchone()[0] for k, v in queries.items()}
