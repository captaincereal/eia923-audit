# Missing MSHA IDs in PUDL v2026.12.0

Author: captaincereal

Zero of the 6,551 published coal receipts for 2024 have an MSHA mine ID. A direct count of the published Parquet shows the same pattern in every year from 2008 through 2024. The gap stops there: 6,309 of 6,402 receipts have an ID in 2025, and 3,931 of 3,976 in 2026.

PUDL issue [#4432](https://github.com/catalyst-cooperative/pudl/issues/4432) already reports that `mine_id_msha` is populated only for 2025. This audit adds a receipt-level comparison with EIA's 2024 workbook and a likely cause.

EIA did report IDs for many of those deliveries. Of 6,421 one-to-one matches between the 2024 EIA workbook and PUDL's published table, 6,368 had an ID in EIA and a blank in PUDL. The other 53 had no source ID. We set aside 130 rows on each side because they shared 65 ambiguous keys. Matching uses plant, month, purchase type, fuel code, supplier and quantity. It does not use mine fields. A unique key on both sides can still pair different receipts. Since every published 2024 ID is blank, the ID comparison cannot detect that error.

I started with a January 2024 receipt for E C Gaston. Row 11 of the EIA workbook lists MSHA ID `1503627` for 11,611 tons from Blackhawk Coal Sales. The PUDL core receipt links to mine record 103, which has county FIPS `21193` and a blank MSHA ID.

## The 284 receipts outside the published table

The core table contains 6,835 coal receipts for 2024. Comparing core and published rows by receipt key and multiplicity accounts for the whole gap of 284. The core-only receipts belong to eight plants with no 2024 coal receipts in the published table. A separate check, not included here, reported that those plants lacked utility IDs for 2024. This is consistent with PUDL's [output code](https://docs.catalyst.coop/pudl/en/stable/_modules/pudl/output/eia923.html), which drops rows missing a plant or utility ID after joining plant and utility information. The bundled audit reports the 284 as unmatched and does not run that utility lookup.

## Where the ID disappears

The included regression test uses synthetic data to demonstrate how pandas string cleanup can turn numeric IDs into nulls in a mixed column. A separate replay used PUDL v2026.12.0's extractor and transform functions with stubs for parts of the build. It recorded Gaston's ID as `1503627.0` after import and null after cleanup. That replay is outside this ZIP. This package does not run PUDL's full build or test a fix against it.

## Run the 2024 audit

Extract the ZIP and open the `captaincereal_eia923_audit` folder. Put the published receipts Parquet next to `audit.py`. Create a `work` folder there too, and put the source ZIP and the two core Parquets in it. The paths below are relative to `captaincereal_eia923_audit`.

| Destination after extraction | Source |
|---|---|
| `out_eia923__fuel_receipts_costs.parquet` | [Published receipts](https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.12.0/out_eia923__fuel_receipts_costs.parquet) |
| `work/eia923_2024.zip` | [Release archive](https://zenodo.org/records/23620187). Download `eia923-2024.zip` and rename it. |
| `work/core_eia923__fuel_receipts_costs.parquet` | [Core receipts](https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.12.0/core_eia923__fuel_receipts_costs.parquet) |
| `work/core_eia923__entity_coalmine.parquet` | [Mine records](https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.12.0/core_eia923__entity_coalmine.parquet) |

Install pandas, pyarrow and openpyxl. The packaging checks used Python 3.13.13, pandas 3.0.3, pyarrow 24.0.0 and openpyxl 3.1.5.

```sh
cd captaincereal_eia923_audit
python -m unittest -v test_audit
python audit.py
```

All four tests should pass. The audit checks the SHA-256 of the EIA workbook and the published Parquet, then prints:

```json
{
  "counts": {
    "EIA total": 6835,
    "PUDL total": 6551,
    "unique pairs": 6421,
    "source ID missing": 53,
    "ID missing in PUDL": 6368,
    "ambiguous keys": 65,
    "EIA ambiguous": 130,
    "PUDL ambiguous": 130,
    "EIA unmatched": 284,
    "PUDL unmatched": 0
  },
  "Gaston": {
    "EIA sheet row": 11,
    "EIA MSHA": 1503627,
    "PUDL mine key": 103,
    "entity MSHA": null,
    "output MSHA": null,
    "county FIPS": "21193"
  }
}
```
