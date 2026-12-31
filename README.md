# Fabric lakehouse reference

HM Land Registry's Price Paid Data, every property sale in England and Wales since 1995, taken from the raw CSV to a Power BI report in Microsoft Fabric.

```mermaid
flowchart LR
    A[Land Registry CSV] -->|nb_01_land| B[Files/landing]
    B -->|nb_02_bronze| C[bronze]
    C -->|nb_03_silver| D[silver]
    C -.failed checks.-> E[silver, rejected rows]
    D -->|nb_04_gold| F[gold star schema]
    F -->|Direct Lake| G[sm_property]
    G --> H[rp_property]
```

| Item | |
|---|---|
| `lh_property` | Lakehouse, one schema per layer |
| `nb_00_functions` | All transforms and checks |
| `nb_01_land` to `nb_04_gold` | One notebook per step |
| `nb_05_maintain` | OPTIMIZE and VACUUM |
| `pl_load`, `pl_maintain` | Monthly load and maintenance |
| `sm_property` | Semantic model, Direct Lake on OneLake |
| `rp_property` | One report page |
| [`terraform`](terraform) | Workspaces, access, Git, deployment pipeline, schedule |

## How the load works

Bronze keeps every column as text. Silver converts types with `try_cast`, so a price like `12O000` (letter O) becomes null, fails a check and lands in `silver.price_paid_rejected`. If more than 1% of a file fails, silver isn't touched.

The monthly file contains additions, changes and deletions. A row is only applied if its month is the same as or later than the one in silver, so old months can be rerun safely. Deleted sales are flagged, not removed.

Land Registry overwrites the monthly file each time. If you miss one, the load stops and you need a full reload.

Gold is rebuilt on every run, with V-Order on for Direct Lake. A month of changes touches sales from many years, so a merge wouldn't save much.

## Set it up

1. Fork this and follow [the Terraform steps](terraform), or connect one Runtime 2.0 workspace to your fork by hand with the folder set to `fabric`.
2. Set `WorkspaceId` and `LakehouseId` in `sm_property`.
3. Turn off "Keep your Direct Lake data up to date" on the model. `nb_04_gold` refreshes it when all four tables are written.
4. Run `pl_load` with `load_type` set to `full`. The complete file is 5.3 GB. For a quick try, set `file_name` to a single year such as `pp-2025.csv`.

Terraform schedules the monthly run for the 1st. The new file comes out on the 20th working day of the month before.

## Tests

```
pip install -r requirements-dev.txt
pytest
```

Needs Java 21. The tests run the actual notebooks on local Spark and Delta with made-up sales. Use `pytest -m "not delta"` if you can't reach Maven.

Not yet run in a real Fabric workspace, so `notebookutils`, OneLake paths and the model refresh are only tested with stand-ins. The report hasn't been opened in Power BI.

## Data

> Contains HM Land Registry data © Crown copyright and database right 2021. This data is licensed under the Open Government Licence v3.0.

Include that if you publish anything from it. The addresses have [extra conditions](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads) from Royal Mail and Ordnance Survey. No Land Registry data is stored in this repository.

Code is MIT licensed.
