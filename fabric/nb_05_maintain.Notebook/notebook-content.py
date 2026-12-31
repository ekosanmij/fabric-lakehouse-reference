# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# MARKDOWN ********************

# # Maintain
# Gold is rewritten on every load, so it only needs VACUUM.

# CELL ********************

%run nb_00_functions

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

root = lakehouse_path()

for table in ("bronze/price_paid", "silver/price_paid", "silver/price_paid_rejected"):
    spark.sql(f"OPTIMIZE delta.`{root}/Tables/{table}`")

for table in ("bronze/price_paid", "silver/price_paid", "silver/price_paid_rejected",
              "gold/dim_date", "gold/dim_location", "gold/dim_property", "gold/fact_sale"):
    spark.sql(f"VACUUM delta.`{root}/Tables/{table}` RETAIN 168 HOURS")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
