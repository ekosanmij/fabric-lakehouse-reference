# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# MARKDOWN ********************

# # Silver
# Bad rows go to `silver.price_paid_rejected`. A full load replaces the table, a monthly one is merged.

# PARAMETERS CELL ********************

load_month = "2026-12"
load_type = "change"
file_name = ""
max_reject_rate = 0.01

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
sales_path = f"{root}/Tables/silver/price_paid"

if load_type == "change":
    exists = notebookutils.fs.exists(sales_path)
    last_loaded = spark.read.format("delta").load(sales_path).agg(F.max("load_month")).first()[0] if exists else None
    check_no_missed_month(last_loaded, load_month)

bronze = spark.read.format("delta").load(f"{root}/Tables/bronze/price_paid")
bronze = bronze.where((F.col("load_month") == load_month) & (F.col("source_file") == file_name))
checked = check_sales(type_sales(bronze)).cache()
rejected = checked.where(F.size("failed_checks") > 0)
good = one_row_per_sale(checked.where(F.size("failed_checks") == 0).drop("failed_checks"))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

(rejected.write.format("delta").mode("overwrite").partitionBy("load_month")
    .option("replaceWhere", f"load_month = '{load_month}'")
    .save(f"{root}/Tables/silver/price_paid_rejected"))

total, bad = checked.count(), rejected.count()
check_reject_rate(bad, total, max_reject_rate)

if load_type == "full":
    good.write.format("delta").mode("overwrite").save(sales_path)
else:
    merge_sales(spark, good, sales_path)
print(f"{total:,} rows read, {bad:,} rejected")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
