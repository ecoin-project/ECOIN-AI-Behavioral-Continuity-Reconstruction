"""Read-only legacy cell contract adapter; no network, conversion, or persistence.
Only a local, owner-authorized input may be loaded. CLI output is aggregate only.
Structural validity is not canonical adoption or validation of classifications.
"""
from collections import Counter
from copy import deepcopy
import argparse
import json
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
# Field names, not source definitions. Keep all additional fields intact.
TEXT_FIELDS = ("id", "D", "Function", "title", "input", "work", "output", "cell_gate",
               "exclude", "unknown_rule", "return_rule", "definition_status",
               "operational_status", "observed_event_classification")
LIST_FIELDS = ("next_cells", "cognitive_reference_concepts", "method_skills", "AI_skills",
               "roles", "credit_roles", "sources", "external_research", "comparative_frameworks")
MAP_FIELDS = ("scale_requirements", "stage_requirements", "inherited_contract", "horizon_requirements")


def unique_object(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k] = v
    return out


class LocalCellContract:
    """Separate axis-pair identity from observation, time, roles and evaluation.

    Do not use this structural adapter to promote definitions, infer addresses,
    assign observations, authorize actions, or build an API request.
    """
    def __init__(self, document):
        if not isinstance(document, dict):
            raise ValueError("expected contract object")
        self._doc = deepcopy(document)
        domains, functions, cells = (self._doc.get(k) for k in ("D", "functions", "cells"))
        if (not isinstance(domains, dict) or len(domains) != 8 or
                not isinstance(functions, dict) or len(functions) != 9 or
                not isinstance(cells, list) or len(cells) != 72):
            raise ValueError("expected complete 8 by 9 legacy structure")
        self._by_id = {}
        self._by_pair = {}
        for cell in cells:
            if not isinstance(cell, dict):
                raise ValueError("expected cell object")
            for key in TEXT_FIELDS:
                if not isinstance(cell.get(key), str) or not cell[key].strip():
                    raise ValueError(f"missing/invalid text field: {key}")
            for key in LIST_FIELDS:
                if not isinstance(cell.get(key), list):
                    raise ValueError(f"missing/invalid list field: {key}")
            for key in MAP_FIELDS:
                if not isinstance(cell.get(key), dict):
                    raise ValueError(f"missing/invalid map field: {key}")
            pair = (cell["D"], cell["Function"])
            if (pair[0] not in domains or pair[1] not in functions or
                    pair in self._by_pair or cell["id"] in self._by_id):
                raise ValueError("unknown or duplicate legacy cell identity")
            self._by_id[cell["id"]] = cell
            self._by_pair[pair] = cell["id"]
        if set(self._by_pair) != {(d, f) for d in domains for f in functions}:
            raise ValueError("incomplete legacy grid")
        for cell in cells:
            if any(not isinstance(link, str) or link not in self._by_id for link in cell["next_cells"]):
                raise ValueError("unresolved next-cell reference")

    @classmethod
    def load(cls, file):
        with Path(file).open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("input exceeds local audit limit")
        return cls(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object))

    def inspect_local(self, domain, function):
        """For trusted local UI only; contains original fields. Never send to API/Git."""
        return deepcopy(self._by_id[self._by_pair[(domain, function)]])

    def summary(self):
        cells = list(self._by_id.values())
        branches = self._doc.get("branches", [])
        role_registry = self._doc.get("role_registry", [])
        known = {b["id"] for b in branches if isinstance(b, dict) and isinstance(b.get("id"), str)}
        unresolved = sum(1 for r in role_registry if isinstance(r, dict)
                         for b in r.get("branches", []) if isinstance(b, str) and b not in known)
        # Values, source references, paths and IDs are intentionally omitted.
        return {
            "cell_count": len(cells), "distinct_axis_pairs": len(self._by_pair),
            "fields_nonempty": {key: sum(bool(c.get(key)) for c in cells)
                                for key in (*TEXT_FIELDS, *LIST_FIELDS, *MAP_FIELDS)},
            "unresolved_role_branch_references": unresolved,
            "status": "structural check only; operational authority unchanged",
        }


def main():
    parser = argparse.ArgumentParser(description="Local legacy cell structure audit (aggregate only)")
    parser.add_argument("file", help="owner-authorized local JSON (do not commit)")
    args = parser.parse_args()
    try:
        result = LocalCellContract.load(args.file).summary()
    except (ValueError, OSError, TypeError, KeyError):
        # Suppress filenames and raw input from logs.
        parser.exit(2, "Local contract rejected; inspect input privately.\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
