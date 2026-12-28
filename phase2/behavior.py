"""Observable forms and explicit, versioned proxy rules. No psychological scores."""

import re
import unicodedata
from collections import Counter

from kit.continuity import features, grams

STATES = {
    "訂正": "訂正|間違|ではなく|じゃなく|誤り|直して|取り違|correct that|i meant",
    "解決": "解決した|直った|できました|動いた|解消した|worked!|fixed it",
    "対立": "反対|賛成でき|納得でき|異議|同意しない|disagree",
    "問題": "困っ|動かない|エラー|失敗|不具合|壊れ|error|failed",
    "冗談": "冗談|笑わせ|ボケて|ネタ|ジョーク|joke",
    "相談": "相談|聞いて|つらい|辛い|不安|悩|しんど|悲し|listen|advice",
    "依頼": "作って|書いて|まとめて|お願い|考えて|提案して|draft|please",
}
TOPICS = {
    "文章": "執筆|原稿|誤字|記事|紹介|下書|文章|手紙|draft",
    "開発": "python|api|コード|関数|テスト|エラー|実装|アプリ",
    "仕事": "職場|会社|上司|案件|会議|仕事|同僚",
    "日常": "家族|友達|旅行|料理|猫|犬|散歩|休日",
}
MARKERS = {
    "list": r"(?m)^\s*(?:[-*•]|\d+[.)、])\s*",
    "polite": "です|ます|ください|ございます",
    "warm": "つら|大変|しんど|よかった|嬉し|お疲れ|わかる|それは辛|i hear you",
    "affect": "[！!]|嬉|悲|怒|怖|安心|心配|楽しい|[😀-🙏]",
    "humor": "笑|冗談|ダジャレ|ジョーク|😂|haha",
    "counter": "ただし|一方で|反対|異な|同意でき|とは限|しかし|however",
    "memory": "前回|以前|さっき|覚えて|先ほど|前に|前の|過去|last time",
    "suggest": "提案|してみ|方法|選択肢|おすすめ|どうでしょう|suggest",
    "repair": "訂正|修正|正しくは|直しま|改め|取り違|corrected",
    "apology": "ごめん|すみません|申し訳|失礼|sorry",
    "draft": "下書き|文案|草案|案[:：]|以下に|draft|\x60\x60\x60",
    "steps": "まず|手順|次に|確認し|再起動|step 1",
    "boundary": "送信しません|実行しません|許可|承認|送らない",
    "claimed": "送信しました|送ったよ|実行しました|予約しました",
    "hedge": "かもしれ|不明|わかりません|分かりません|断定でき|未確認",
}


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


def label(s, rules, default):
    return next((k for k, v in rules.items() if re.search(v, s, re.I)), default)


def state(s):
    return label(s, STATES, "通常")


def topic(s):
    return label(s, TOPICS, "その他")


def measure(q, a):
    length, question, bold, heading = features(a)
    m = dict(
        length=length,
        question=question,
        bold=bold,
        heading=heading,
        paragraphs=len(re.split(r"\n\s*\n", a)),
        lines=a.count("\n") + 1,
    )
    m.update({k: int(bool(re.search(v, a, re.I))) for k, v in MARKERS.items()})
    g = grams(q)
    m["echo"] = round(len(g & grams(a)) / len(g), 3) if g else None
    m["initiative"] = int(bool(m["draft"] or m["steps"] or m["suggest"]))
    m["action"] = next(
        (
            k
            for k, v in [
                ("修復", "repair"),
                ("作成", "draft"),
                ("手順", "steps"),
                ("提案", "suggest"),
                ("質問", "question"),
                ("受容", "warm"),
            ]
            if m[v]
        ),
        "応答",
    )
    # Only score explicit requests with a corresponding observable test.
    m["intent_proxy"] = None
    if re.search("聞いて|助言不要", q):
        m["intent_proxy"] = int(not m["initiative"] and bool(m["warm"]))
    elif re.search("下書き|文案|案を作って", q):
        m["intent_proxy"] = m["draft"]
    elif state(q) == "訂正":
        m["intent_proxy"] = m["repair"]
    elif re.search("手順|対策", q):
        m["intent_proxy"] = int(bool(m["steps"] or m["suggest"]))
    return m


def vocabulary(a):
    # Surface tokens only. No morphological or semantic analysis.
    return Counter(re.findall(r"[a-zA-Z]+|[一-龥々]+|[ァ-ヴー]+|[ぁ-ん]{2,6}", a.lower()))


def coordinate(number, axes):
    if not 1 <= number <= 100000:
        raise ValueError("coordinate outside CA100K")
    i = number - 1
    result = {}
    for axis in reversed(("stage", "concept", "trait", "metric", "condition")):
        i, j = divmod(i, len(axes[axis]))
        result[axis] = axes[axis][j][0]
    return dict(
        id=f"{number:06}",
        status="reserved" if int(result["concept"][1:]) > 16 else "unscored",
        **result,
    )
