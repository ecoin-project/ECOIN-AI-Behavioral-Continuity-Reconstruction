"""Produce a self-contained demonstration from the synthetic fixture only."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .analysis import choices, stats
from .archive import connect, private
from .experiment import compare
from .fixture import TEST
from .server import document


def make_report(output):
    with TemporaryDirectory() as t:
        d = Path(t) / "demo"
        report = compare(d)
        db = connect(d / "lab")
        try:
            bundle = dict(
                config=choices(db),
                summary=stats(db, {}),
                benchmark=report,
                prompts={str(i): q for i, (q, _) in enumerate(TEST, 17)},
            )
            with private(output).open("x", encoding="utf8") as f:
                f.write(document(bundle))
        finally:
            db.close()


if __name__ == "__main__":
    make_report(sys.argv[1])
