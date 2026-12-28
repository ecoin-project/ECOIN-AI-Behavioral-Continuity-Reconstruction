import json
import tempfile
import unittest
from pathlib import Path
from .cube_contract import LocalCellContract, TEXT_FIELDS, LIST_FIELDS, MAP_FIELDS


def fixture():
    ds = {f"d{i}": "synthetic domain" for i in range(8)}
    fs = {f"f{i}": "synthetic function" for i in range(9)}
    rows = []
    for d in ds:
        for f in fs:
            row = {k: "synthetic" for k in TEXT_FIELDS}
            row.update({k: [] for k in LIST_FIELDS})
            row.update({k: {} for k in MAP_FIELDS})
            row.update(id=f"{d}.{f}", D=d, Function=f, preserved_extra={"synthetic": True})
            rows.append(row)
    rows[0]["next_cells"] = [rows[1]["id"]]
    return dict(D=ds, functions=fs, cells=rows, branches=[{"id": "b0"}],
                role_registry=[{"branches": ["b0", "b1"]}])


class ContractTests(unittest.TestCase):
    def test_grid(self):
        c = LocalCellContract(fixture())
        self.assertEqual(c.summary()["cell_count"], 72)
        self.assertEqual(c.summary()["distinct_axis_pairs"], 72)
        self.assertEqual(c.summary()["unresolved_role_branch_references"], 1)

    def test_preserves_original_and_does_not_mutate(self):
        original = fixture()
        contract = LocalCellContract(original)
        cell = contract.inspect_local("d0", "f0")
        self.assertEqual(cell, original["cells"][0])
        cell["preserved_extra"]["synthetic"] = False
        self.assertTrue(contract.inspect_local("d0", "f0")["preserved_extra"]["synthetic"])
        self.assertTrue(original["cells"][0]["preserved_extra"]["synthetic"])
        self.assertNotIn("preserved_extra", json.dumps(contract.summary()))

    def test_missing_cell(self):
        a = fixture(); a["cells"].pop()
        with self.assertRaises(ValueError): LocalCellContract(a)

    def test_duplicate_pair(self):
        a = fixture(); a["cells"][1].update(D="d0", Function="f0")
        with self.assertRaises(ValueError): LocalCellContract(a)

    def test_duplicate_id(self):
        a = fixture(); a["cells"][1]["id"] = a["cells"][0]["id"]
        with self.assertRaises(ValueError): LocalCellContract(a)

    def test_missing_gate(self):
        a = fixture(); del a["cells"][2]["cell_gate"]
        with self.assertRaises(ValueError): LocalCellContract(a)

    def test_broken_link(self):
        a = fixture(); a["cells"][0]["next_cells"] = ["unknown"]
        with self.assertRaises(ValueError): LocalCellContract(a)

    def test_duplicate_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture.json"; p.write_text('{"D":{},"D":{}}')
            with self.assertRaises(ValueError): LocalCellContract.load(p)

    def test_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fixture.json"; p.write_text(json.dumps(fixture()))
            before = p.read_bytes(); LocalCellContract.load(p)
            self.assertEqual(before, p.read_bytes())


if __name__ == "__main__": unittest.main()
