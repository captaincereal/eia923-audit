# Missing MSHA IDs in PUDL v2026.12.0

Author: captaincereal

Zero of the 6,551 published coal receipts for 2024 have an MSHA mine ID. A direct count of the published Parquet shows the same pattern in every year from 2008 through 2024. In the earlier count, the pattern changed after 2024: 6,309 of 6,402 receipts have an ID in 2025, and 3,931 of 3,976 in 2026.

PUDL issue [#4432](https://github.com/catalyst-cooperative/pudl/issues/4432) already reports that `mine_id_msha` is populated only for 2025. This audit adds a receipt-level comparison with EIA's 2024 workbook and a possible explanation.

EIA did report IDs for many of those deliveries. Of 6,421 one-to-one matches between the 2024 EIA workbook and PUDL's published table, 6,368 had an ID in EIA and a blank in PUDL. The other 53 had no source ID. We set aside 130 rows on each side because they shared 65 ambiguous keys. Matching uses plant, month, purchase type, fuel code, supplier and quantity. It does not use mine fields. A unique key on both sides can still pair different receipts. Since every published 2024 ID is blank, the ID comparison cannot detect that error.

I started with a January 2024 receipt for E C Gaston. Row 11 of the EIA workbook lists MSHA ID `1503627` for 11,611 tons from Blackhawk Coal Sales. The PUDL core receipt links to mine record 103, which has county FIPS `21193` and a blank MSHA ID.

The original count treats a nonblank source ID normalized to zero as present; `15-1953` is mapped to zero under that convention. Zero is not a verified MSHA identifier. The revised audit reports those cases separately, including those missing in PUDL, so the historical 6,368 count should not be interpreted as a count of independently validated mine identifiers. The reason for the legacy mapping has not been independently established.

## The 284 receipts outside the published table

The core table contains 6,835 coal receipts for 2024. Comparing core and published rows by receipt key and multiplicity accounts for the whole gap of 284. The core-only receipts belong to eight plants with no 2024 coal receipts in the published table. A separate check, not included here, reported that those plants lacked utility IDs for 2024. This is consistent with PUDL's [output code](https://docs.catalyst.coop/pudl/en/stable/_modules/pudl/output/eia923.html), which drops rows missing a plant or utility ID after joining plant and utility information. The bundled audit reports the 284 as unmatched and does not run that utility lookup.

## Where the ID disappears

The included regression test uses synthetic data to demonstrate how pandas string cleanup can turn numeric IDs into nulls in a mixed column. A separate replay used PUDL v2026.12.0's extractor and transform functions with stubs for parts of the build. It recorded Gaston's ID as `1503627.0` after import and null after cleanup. That replay is not included here, so the exact cleanup step remains a hypothesis for readers reproducing this package. The bundled trace establishes that the ID is already missing in the core mine entity, before the final output join. This package does not run PUDL's full build or test a fix against it.

## Run the 2024 audit

Open the extracted project folder or clone this repository. Put the published receipts Parquet next to `audit.py`. Create a `work` folder there too, and put the source ZIP and the two core Parquets in it. The paths below are relative to the project folder.

| Destination after extraction | Source |
|---|---|
| `out_eia923__fuel_receipts_costs.parquet` | [Published receipts](https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.12.0/out_eia923__fuel_receipts_costs.parquet) |
| `work/eia923_2024.zip` | [Release archive](https://zenodo.org/records/23620187). Download `eia923-2024.zip` and rename it. |
| `work/core_eia923__fuel_receipts_costs.parquet` | [Core receipts](https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.12.0/core_eia923__fuel_receipts_costs.parquet) |
| `work/core_eia923__entity_coalmine.parquet` | [Mine records](https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/v2026.12.0/core_eia923__entity_coalmine.parquet) |

I ran the revised audit using Python 3.13.13, pandas 3.0.3, pyarrow 24.0.0 and openpyxl 3.1.5 in a new virtual environment. All eight unit tests passed, and the full audit reproduced the original counts and Gaston trace.

The included `core_hashes.json` contains the SHA-256 hashes I recorded after downloading both core Parquet files directly from PUDL v2026.12.0. The audit checks these hashes before using the files. They are fingerprints of the downloaded files, not independently published checksums.

Run from the project folder:

```sh
python -m pip install -r requirements.txt
python -m unittest -v test_audit
python audit.py --core-hashes core_hashes.json
```

All eight tests should pass. The audit checks the SHA-256 of the EIA workbook, published Parquet and both core Parquets before using them. The original run printed the following counts and trace. The revised audit also reports any source IDs normalized to zero separately (without changing the original counting convention).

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

## Sources and attribution

- U.S. Energy Information Administration, [Form EIA-923](https://www.eia.gov/electricity/data/eia923/), 2024 final workbook (archived input linked above).
- Catalyst Cooperative, Public Utility Data Liberation (PUDL), v2026.12.0, versioned tables linked above; [software release DOI](https://doi.org/10.5281/zenodo.25026523). PUDL data is licensed CC BY 4.0 and PUDL code is MIT licensed. See [citation guidance](https://docs.catalyst.coop/pudl/en/stable/citations_media/how_to_cite_pudl.html).

This is a standalone audit, not an upstream PUDL patch. The license for this repository has not been selected. If submitting a PUDL pull request, follow its [contribution and LLM disclosure policy](https://docs.catalyst.coop/pudl/en/stable/CONTRIBUTING.html#llm-use-policy).
