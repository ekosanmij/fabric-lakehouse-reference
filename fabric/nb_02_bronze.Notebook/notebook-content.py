# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# MARKDOWN ********************

# # Bronze
# One partition per month and file, replaced on a rerun.

# PARAMETERS CELL ********************

load_month = "2026-12"
load_type = "change"
file_name = ""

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

file_name = file_name or FILES[load_type]
root = lakehouse_path()

(spark.read.csv(f"{root}/Files/landing/{load_month}/{file_name}", schema=", ".join(f"{c} STRING" for c in COLUMNS), escape='"')
    .withColumns({"load_month": F.lit(load_month), "source_file": F.lit(file_name), "loaded_at": F.current_timestamp()})
    .write.format("delta").mode("overwrite")
    .partitionBy("load_month", "source_file")
    .option("replaceWhere", f"load_month = '{load_month}' AND source_file = '{file_name}'")
    .save(f"{root}/Tables/bronze/price_paid"))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
