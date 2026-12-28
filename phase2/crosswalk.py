"""python -m phase2.crosswalk PATH_TO_ConceptCollection.json > new.csv"""

import csv
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    axes = json.loads((Path(__file__).parents[1] / "atlas/axes.json").read_text(encoding="utf8"))
    entries = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))["entries"]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["ecoin", "name", "legacy_id", "evidence"])
    for code, name in axes["concept"] + [
        ("", n)
        for n in [
            "response inhibition",
            "confidence judgment",
            "metacognition",
            "performance monitoring",
        ]
    ]:
        match = [x["id"] for x in entries if x["name"].casefold() == name.casefold()]
        if name == "未定義":
            writer.writerow([code, name, "", "reserved"])
        else:
            if len(match) != 1:
                raise ValueError(name)
            writer.writerow([code, name, match[0], "label_only" if code else "unassigned"])
