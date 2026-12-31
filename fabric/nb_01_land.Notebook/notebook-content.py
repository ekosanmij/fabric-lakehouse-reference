# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# MARKDOWN ********************

# # Land
# `load_type` is `full` for the complete history or `change` for the monthly file.

# PARAMETERS CELL ********************

load_month = "2026-12"
load_type = "change"
file_name = ""
base_url = "https://price-paid-data.publicdata.landregistry.gov.uk"

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

%run nb_00_functions

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import os
import requests

file_name = file_name or FILES[load_type]
local = f"/tmp/{file_name}"
target = f"{lakehouse_path()}/Files/landing/{load_month}/{file_name}"

with requests.get(f"{base_url}/{file_name}", stream=True, timeout=60, headers={"Accept-Encoding": "identity"}) as response:
    response.raise_for_status()
    with open(local, "wb") as f:
        for chunk in response.iter_content(8 * 1024 * 1024):
            f.write(chunk)
    size, expected = os.path.getsize(local), int(response.headers.get("Content-Length", 0))

if size == 0 or (expected and size != expected):
    raise IOError(f"{file_name}: got {size:,} bytes, expected {expected:,}")

if notebookutils.fs.exists(target):
    notebookutils.fs.rm(target)
notebookutils.fs.cp(f"file:{local}", target)
os.remove(local)
print(f"Landed {size:,} bytes in {target}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
