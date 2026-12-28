"""Offline, per-session helper. Never sends, stores or executes chat content."""
import json
import re
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

OPTIONS = {
    "tone": {"warm": "柔らかい言葉を使う", "plain": "簡潔に話す"},
    "humor": {"light": "場面に合えば軽い冗談も使う", "off": "冗談を控える"},
    "mode": {"listen": "まず話を聞く。解決策を急がない",
             "draft": "必要な情報があれば下書きまで進める。外部操作はしない"},
}
POLICY = ("現在の依頼と訂正を優先する。記憶や実行結果を作らない。"
          "下書きの完成と問題の解決を分ける。中断を尊重する。"
          "過去のAIと同一だと主張しない。")
RISK = re.compile(r"@|https?://|(?:/(?:Users|home|root|private|mnt)/|[A-Z]:\\)|(?:\d[ -]?){10}|"
                  r"BEGIN .*PRIVATE KEY|(?:token|password|secret|api[_ -]?key)\s*[:=]|"
                  r"(?:sk-|gh[pousr]_)[\w-]{8,}", re.I)


def infer(rows):
    """Each row is a human-coded partial observation for ONE situation."""
    possible = {k: set(v) for k, v in OPTIONS.items()}
    seen = set()
    for row in rows:
        for k, v in row.items():
            if k not in OPTIONS or v not in OPTIONS[k]:
                raise ValueError("unsupported observation")
            possible[k].intersection_update([v])
            seen.add(k)
    return {k: ("missing" if k not in seen else
                "conflict" if not values else next(iter(values)))
            for k, values in possible.items()}


def scan(payload, executable):
    path = Path(executable)
    if not path.is_absolute() or not path.is_file():
        raise PermissionError("scanner unavailable")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            result = subprocess.run(
                [str(path), "stdin", "--redact=100", "--no-banner"],
                input=payload, cwd=tmp, env={}, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=12, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise PermissionError("scan unavailable") from None
        if result.returncode:
            raise PermissionError("scan blocked")


class Review:
    """Trusted server creates one instance per authenticated session, serial use."""
    def __init__(self, scanner):
        self.scanner = scanner
        self.cancel()

    def cancel(self):
        self._pending = None

    def preview(self, *, question, model, approved, destination, cost_limit,
                draft_ready=False, resolved=False):
        self.cancel()
        if not all(type(v) is str and v.strip() and len(v) <= 2000
                   for v in (question, model, destination, cost_limit)):
            raise ValueError("missing or oversized field")
        if not re.fullmatch(r"[a-zA-Z0-9._-]{1,100}", model):
            raise ValueError("invalid model label")
        if type(draft_ready) is not bool or type(resolved) is not bool:
            raise ValueError("invalid status")
        if RISK.search(question):
            raise PermissionError("review sensitive text locally")
        rules = []
        for k, v in approved.items():
            if k not in OPTIONS or v not in OPTIONS[k]:
                raise ValueError("only confirmed choices")
            rules.append(OPTIONS[k][v])
        data = dict(current_request=question, reviewed_preferences=rules,
                    draft_ready=draft_ready, user_confirmed_resolution=resolved)
        body = dict(model=model, store=False, instructions=POLICY,
                    input=json.dumps(data, ensure_ascii=False))
        packet = json.dumps(dict(review_id=secrets.token_hex(16), destination=destination, cost_limit=cost_limit,
                                 body=body), ensure_ascii=False).encode()
        scan(packet, self.scanner)
        self._pending = (packet, time.monotonic() + 120)
        return packet

    def release(self, shown, *, confirmed=False):
        pending = self._pending
        self.cancel()
        if (confirmed is not True or not pending or type(shown) is not bytes
                or shown != pending[0] or time.monotonic() >= pending[1]):
            raise PermissionError("new review required")
        return json.loads(shown)
