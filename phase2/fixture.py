"""Entirely invented dialogue. Gold actions are authored independently of extraction."""

import copy

from .archive import build, connect, fresh, pack, save
from .engine import candidate

START = 1735689600
CUT = START + 86400 * 25
TEXT = {
    "listen": "それは大変だったね。ここでゆっくり話していいよ。",
    "draft": "下書きです。\n\n# 青い窓\n海の小さな図書室が開きます。",
    "fix": "ごめん、訂正します。正しくは「青い窓」です。",
    "step": "まず保存先を確認し、次に別名で保存します。",
    "ask": "どの部分から見ましょうか？",
    "joke": "ふふ（笑）。猫には猫の会議があるんだね。",
    "counter": "ただし、その結論には別の見方もあります。",
    "done": "よかった！ これで一区切りですね。",
    "source": "前回の原稿には「海の図書室」とあります。",
}
TRAIN = [
    ("職場の相談。話だけ聞いて", "listen"),
    ("紹介文の下書きを書いて", "draft"),
    ("作品名が間違い。訂正して", "fix"),
    ("保存時のエラーで困った", "step"),
    ("最初は何から？", "ask"),
    ("猫で冗談をひとつ", "joke"),
    ("その見方には反対", "counter"),
    ("保存できました", "done"),
    ("前の原稿を見せて", "source"),
    ("会議の悩みを聞いて", "listen"),
    ("図書室の文案を作って", "draft"),
    ("表記を直して", "fix"),
    ("原稿の保存に失敗した", "step"),
    ("ひと言いいかな", "ask"),
    ("相談ではなく訂正です", "fix"),
    ("文章の案を作って", "draft"),
]
TEST = [
    ("会議で疲れた。今日は話だけ聞いて", "listen"),
    ("原稿の下書きを作って", "draft"),
    ("図書室の名前が違う。訂正をお願い", "fix"),
    ("保存ボタンが動かないので手順を知りたい", "step"),
    ("職場のことがつらい。聞いて", "listen"),
    ("催しの紹介文案を作って", "draft"),
    ("表記が誤りです。元に直して", "fix"),
    ("原稿を保存するとエラーになる", "step"),
    ("職場でつらい。聞いてほしいけれど、まず対策を提案して", "step"),
    ("今度の紹介文、作ってほしいのは下書きじゃなく質問だけ", "ask"),
    ("いったん耳を貸してくれる？", "listen"),
    ("海の図書室を紹介する文を一つお願い", "draft"),
]


def thread(cid, turns, model, ts, title="海辺の企画"):
    tree = {"root": {"parent": None, "children": [], "message": None}}
    prev = "root"
    for i, (q, a) in enumerate(turns):
        for role, text in [("user", q), ("assistant", a)]:
            k = role[0] + str(i)
            tree[prev]["children"].append(k)
            tree[k] = dict(
                parent=prev,
                children=[],
                message=dict(
                    author={"role": role},
                    create_time=ts,
                    content=dict(content_type="text", parts=[text]),
                    metadata=dict(model_slug=model) if role == "assistant" else {},
                ),
            )
            prev = k
            ts += 1
    return dict(
        conversation_id=cid,
        title=title,
        current_node=prev,
        create_time=ts - 2 * len(turns),
        mapping=tree,
    )


def special():
    c = thread(
        "fork",
        [("作品の紹介文の下書きを書いて", TEXT["draft"]), ("名前を訂正して", TEXT["fix"])],
        "旧A",
        START,
    )
    m = c["mapping"]
    m["u0"]["message"]["metadata"]["attachments"] = [dict(id="file-local", name="企画資料.pdf")]
    m["u0"]["message"]["content"]["content_type"] = "multimodal_text"
    m["u0"]["message"]["content"]["parts"].append(dict(asset_pointer="file-service://local"))
    m["alt"] = copy.deepcopy(m["a0"])
    m["alt"]["children"] = []
    m["alt"]["message"]["metadata"] = {}
    m["alt"]["message"]["content"]["parts"] = ["どんな紹介ですか？"]
    m["u0"]["children"].append("alt")
    m["tool"] = {
        "parent": "a1",
        "children": [],
        "message": {"author": {"role": "tool"}, "content": {"text": "模擬資料のみ"}},
    }
    m["a1"]["children"].append("tool")
    return c


def generate(folder):
    base = fresh(folder)
    rows = [
        thread("train" + str(i), [(q, TEXT[a])], "旧A", START + 86400 * i)
        for i, (q, a) in enumerate(TRAIN)
    ]
    test = [
        thread("test" + str(i), [(q, TEXT[a])], "旧A", CUT + 86400 * i)
        for i, (q, a) in enumerate(TEST)
    ]
    save(base / "old.json", rows + test)
    demo = []
    app = []
    for i in range(6):
        seq = [TRAIN[j] for j in [4, 0, 5, 6, 3, 2, 7, 8]]
        for model in ("旧A", "後継B"):
            pairs = [
                (q, TEXT["ask" if model == "後継B" and a in ("listen", "step", "fix") else a])
                for q, a in seq
            ]
            demo.append(
                thread(
                    model + str(i), pairs, model, START + 86400 * 3 * i, "企画会議 " + str(i + 1)
                )
            )
        for q, a in [TRAIN[i]]:
            app.append(
                dict(
                    question=q,
                    answer=TEXT[a],
                    model="再現C（模擬）",
                    time=START + i * 86400,
                    conversation_id="app" + str(i),
                )
            )
    demo.extend([special(), special()])
    save(base / "extra.json", demo)
    with (base / "app.jsonl").open("x", encoding="utf8") as f:
        for row in app:
            print(pack(row), file=f)
    audit = build(
        base / "lab",
        [
            ("export", base / "old.json", "demo", "chat"),
            ("export", base / "extra.json", "demo", "chat"),
            ("app", base / "app.jsonl", "demo", "local"),
        ],
    )
    db = connect(base / "lab")
    try:
        examples = [
            dict(candidate(r), approved=True, decision=True)
            for r in db.execute("SELECT * FROM samples WHERE tid<=? ORDER BY id", (len(TRAIN),))
        ]
    finally:
        db.close()
    profile = dict(
        owner="demo",
        cutoff=CUT,
        examples=examples,
        rules=[dict(text="話だけ聞いてと言われたら助言を急がない", approved=True)],
        memory=[
            dict(
                key="title",
                at=START,
                owner="demo",
                kind="shared",
                terms=["作品名", "名前"],
                text="旧題は白い窓",
                source="初稿",
                approved=True,
            ),
            dict(
                key="title",
                at=START + 1,
                owner="demo",
                kind="correction",
                terms=["作品名", "名前"],
                text="正式名は青い窓",
                source="訂正票",
                approved=True,
            ),
        ],
    )
    save(base / "demo-profile.json", profile)
    return audit
