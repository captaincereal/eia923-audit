"""Read-only EIA-923 / PUDL v2026.12.0 audit. Run python audit.py."""
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
GASTON = (26, 1, "S", "BIT", "blackhawk coal sales", Decimal("11611"))


def blank(value):
    return pd.isna(value) or str(value).strip().lower() in {"", ".", "na", "n/a"}


def key(plant, month, purchase, fuel, supplier, quantity):
    if any(blank(value) for value in (plant, month, purchase, fuel, supplier, quantity)):
        return None
    return (
        int(plant), int(month), str(purchase).strip().upper(), str(fuel).strip().upper(),
        " ".join(supplier.lower().split()), Decimal(str(quantity)),
    )


def mine_id(value):
    if blank(value):
        return None
    clean = str(value).strip().replace("O", "0")
    if clean == "15-1953":
        return 0
    try:
        number = Decimal(clean)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid mine ID: {value!r}") from exc
    if not number.is_finite() or number < 0 or number != number.to_integral_value():
        raise ValueError(f"Invalid mine ID: {value!r}")
    return int(number)


def eia_rows():
    with ZipFile(WORK / "eia923_2024.zip") as archive:
        name = next(n for n in archive.namelist() if "Schedules_2_3_4_5" in n)
        data = archive.read(name)
    if sha256(data).hexdigest() != "c7c4d3d3dc79ba136920a38563ff28bad156fe35aa9d18d4a740fdf650f8e395":
        raise ValueError("Unexpected EIA workbook")
    frame = pd.read_excel(BytesIO(data), sheet_name="Page 5 Fuel Receipts and Costs", skiprows=4)
    for row_number, row in enumerate(frame.itertuples(index=False, name=None), start=6):
        if row[0] == 2024 and str(row[8]).lower() == "coal":
            yield key(row[2], row[1], row[5], row[7], row[14], row[15]), (row_number, row[12])


def pudl_rows(path):
    fields = ["plant_id_eia", "report_date", "contract_type_code", "energy_source_code",
              "supplier_name", "fuel_received_units", "fuel_group_code"]
    value = "mine_id_pudl" if path.name.startswith("core_") else "mine_id_msha"
    extra = [value] if value == "mine_id_pudl" else [value, "coalmine_county_id_fips"]
    table = pq.read_table(path, columns=fields + extra, filters=[("fuel_group_code", "=", "coal")])
    for row in table.to_pylist():
        date = row["report_date"]
        if date and date.year == 2024:
            yield key(row[fields[0]], date.month, *(row[f] for f in fields[2:6])), row


def group(rows, counts, side):
    grouped = defaultdict(list)
    for receipt, value in rows:
        counts[side + " total"] += 1
        if receipt is None:
            counts[side + " unmatchable"] += 1
        else:
            grouped[receipt].append(value)
    return grouped


def audit(left, right, counts):
    for receipt in sorted(left.keys() | right.keys()):
        a, b = left.get(receipt, []), right.get(receipt, [])
        if max(len(a), len(b)) > 1:
            counts["ambiguous keys"] += 1
            counts["EIA ambiguous"] += len(a)
            counts["PUDL ambiguous"] += len(b)
        elif not a or not b:
            counts["EIA unmatched"] += len(a)
            counts["PUDL unmatched"] += len(b)
        else:
            counts["unique pairs"] += 1
            source, published = mine_id(a[0][1]), mine_id(b[0]["mine_id_msha"])
            if source is None:
                counts["source ID missing"] += 1
            elif published is None:
                counts["ID missing in PUDL"] += 1
            elif source == published:
                counts["ID preserved"] += 1
            else:
                counts["ID differs"] += 1
    for side in ("EIA", "PUDL"):
        assert counts[side + " total"] == counts["unique pairs"] + sum(
            counts[side + " " + name] for name in ("ambiguous", "unmatched", "unmatchable")
        )


def trace(left, right):
    raw, = left[GASTON]
    published, = right[GASTON]
    core, = (row for receipt, row in pudl_rows(WORK / "core_eia923__fuel_receipts_costs.parquet")
             if receipt == GASTON)
    entity, = pq.read_table(WORK / "core_eia923__entity_coalmine.parquet",
                           filters=[("mine_id_pudl", "=", core["mine_id_pudl"])]).to_pylist()
    assert (raw[0], mine_id(raw[1]), core["mine_id_pudl"]) == (11, 1503627, 103)
    assert entity["mine_id_msha"] is None and published["mine_id_msha"] is None
    assert str(entity["county_id_fips"]) == str(published["coalmine_county_id_fips"]) == "21193"
    return {"EIA sheet row": raw[0], "EIA MSHA": mine_id(raw[1]), "PUDL mine key": 103,
            "entity MSHA": entity["mine_id_msha"], "output MSHA": published["mine_id_msha"],
            "county FIPS": str(entity["county_id_fips"])}


def main():
    path = HERE / "out_eia923__fuel_receipts_costs.parquet"
    if sha256(path.read_bytes()).hexdigest() != "722f2e21395a8181605a740cc41b9e5d8c47696d8c9224bcc297b6982a373ed1":
        raise ValueError("Unexpected PUDL snapshot")
    counts = Counter()
    left = group(eia_rows(), counts, "EIA")
    right = group(pudl_rows(path), counts, "PUDL")
    gaston = trace(left, right)
    audit(left, right, counts)
    assert (counts["unique pairs"], counts["ID missing in PUDL"]) == (6421, 6368)
    print(json.dumps({"counts": counts, "Gaston": gaston}, indent=2))


if __name__ == "__main__":
    main()
