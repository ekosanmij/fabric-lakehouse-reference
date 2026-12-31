# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# MARKDOWN ********************

# # Gold
# Rebuilds the star schema and refreshes the model.

# CELL ********************

%run nb_00_functions

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Off by default in new workspaces. Direct Lake wants it.
spark.conf.set("spark.sql.parquet.vorder.default", "true")

root = lakehouse_path()
sales = spark.read.format("delta").load(f"{root}/Tables/silver/price_paid").where("NOT is_deleted").cache()
first_year, last_year = sales.agg(F.min(F.year("transfer_date")), F.max(F.year("transfer_date"))).first()

tables = {
    "dim_date": date_dimension(spark, first_year, last_year),
    "dim_location": dimension(sales, "location_key", LOCATION),
    "dim_property": dimension(sales, "property_key", PROPERTY),
    "fact_sale": sale_fact(sales).orderBy("date_key"),
}
check_star(
    tables["fact_sale"],
    {"date_key": tables["dim_date"], "location_key": tables["dim_location"], "property_key": tables["dim_property"]},
    sales.count(),
)
for name, table in tables.items():
    table.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(f"{root}/Tables/gold/{name}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import sempy.fabric as fabric

fabric.refresh_dataset("sm_property")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
