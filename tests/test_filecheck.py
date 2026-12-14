from datetime import date

import pandas as pd

from app.pipeline.filecheck import check, fix, match_columns, read

EXPECTED = ["sale_id", "vin", "customer_id", "sale_date", "sale_price"]
TYPES = {"sale_id": {"type": "integer"}, "customer_id": {"type": "integer"}, "sale_date": {"type": "date"},
         "sale_price": {"type": "integer"}, "vin": {"type": "character", "maxlen": 17}}


def row(n, sale_id, customer="5", date="2026-12-01", price="845000"):
    return {"_row": n, "sale_id": sale_id, "vin": "V", "customer_id": customer, "sale_date": date, "sale_price": price}


def test_renamed_column_is_suggested_and_case_differences_auto_match():
    renamed = match_columns(EXPECTED, ["sale_id", "vin", "customer_id", "sale_date", "final_price"])
    assert renamed["missing"] == ["sale_price"] and renamed["suggestions"] == {"final_price": "sale_price"}
    cased = match_columns(EXPECTED, ["Sale ID", "VIN", "Customer ID", "Sale Date", "Sale Price"])
    assert cased["ok"] and cased["auto"]["Sale ID"] == "sale_id"


def test_check_finds_duplicates_existing_empty_formats_and_unknown_refs():
    rows = [row(1, "1"), row(2, "1"), row(3, "2", customer="99", date="31/12/2026", price="8,45,000"),
            row(4, "3", price="")]
    issues, reasons, updates = check(rows, "sale_id", ["sale_id", "sale_price"], TYPES, {"2"},
                                     {"customer_id": ("customers", {"5"})})
    kinds: dict[str, int] = {}
    for i in issues:
        kinds[i["kind"]] = kinds.get(i["kind"], 0) + i["count"]
    assert kinds["duplicate"] == 1 and kinds["empty"] == 1 and kinds["unknown_ref"] == 1 and kinds["format"] == 2
    assert updates == 1 and set(reasons) == {2, 3, 4}


def test_fix_drops_duplicate_copies_and_cleans_formats_but_keeps_row_numbers():
    fixed = fix([row(1, "1"), row(2, "1"), row(3, "2", date="31/12/2026", price="8,45,000")], "sale_id", TYPES)
    assert [r["_row"] for r in fixed] == [1, 3]
    assert fixed[1]["sale_date"] == "2026-12-31" and fixed[1]["sale_price"] == "845000"


def test_excel_date_cells_read_as_plain_dates(tmp_path):
    path = tmp_path / "batch.xlsx"
    pd.DataFrame({"sale_id": [1], "sale_date": [date(2026, 12, 1)]}).to_excel(path, index=False)
    assert read(path)[0]["sale_date"] == "2026-12-01"
