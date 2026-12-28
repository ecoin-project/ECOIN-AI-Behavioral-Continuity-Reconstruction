"""Optional synthetic import and filter benchmark on a fresh private path."""

import resource
import sys
from time import perf_counter

from .analysis import page, stats
from .archive import build, connect, fresh, pack
from .fixture import START, TEXT, TRAIN, thread


def benchmark(path, count):
    d = fresh(path)
    p = d / "large.json"
    with p.open("x", encoding="utf8") as f:
        f.write("[")
        for i in range(count):
            if i:
                f.write(",")
            q, a = TRAIN[i % len(TRAIN)]
            f.write(pack(thread(str(i), [(q, TEXT[a])], "M" + str(i % 3), START + 60 * i)))
        f.write("]")
    t = perf_counter()
    result = build(d / "lab", [("export", p, "demo", "offline")])
    u = perf_counter()
    db = connect(d / "lab")
    try:
        rows = page(db, {"search": "下書き"})
        v = perf_counter()
        total = stats(db, {}, True)
        w = perf_counter()
        assert total["count"] == result["selected_unique"] == count
        print(
            pack(
                dict(
                    n=count,
                    input_bytes=p.stat().st_size,
                    db_bytes=(d / "lab/archive.db").stat().st_size,
                    import_s=round(u - t, 3),
                    search_s=round(v - u, 3),
                    page=len(rows),
                    aggregate_s=round(w - v, 3),
                    maxrss_linux_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                )
            )
        )
    finally:
        db.close()


if __name__ == "__main__":
    benchmark(sys.argv[1], int(sys.argv[2]))
