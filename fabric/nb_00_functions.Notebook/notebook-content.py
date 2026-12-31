# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# MARKDOWN ********************

# # Functions
# Transforms and checks used by the other notebooks.

# CELL ********************

from pyspark.sql import Window, functions as F

LAKEHOUSE = "lh_property"
FILES = {"full": "pp-complete.csv", "change": "pp-monthly-update-new-version.csv"}

# The file has no header row
COLUMNS = [
    "transaction_id", "price", "transfer_date", "postcode", "property_type", "new_build", "tenure",
    "paon", "saon", "street", "locality", "town", "district", "county", "category", "record_status",
]
CODES = {
    "property_type": {"D": "Detached", "S": "Semi-detached", "T": "Terraced", "F": "Flat or maisonette", "O": "Other"},
    "new_build": {"Y": "New build", "N": "Established"},
    "tenure": {"F": "Freehold", "L": "Leasehold"},
    "category": {"A": "Standard", "B": "Additional"},
}


def lakehouse_path():
    """Look it up by name, so the same code runs in every workspace."""
    lakehouse = notebookutils.lakehouse.get(LAKEHOUSE)
    return f"abfss://{lakehouse.workspaceId}@onelake.dfs.fabric.microsoft.com/{lakehouse.id}"

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Silver

# CELL ********************

def type_sales(bronze):
    raw = {c: F.nullif(F.trim(c), F.lit("")) for c in COLUMNS}

    def decode(name):
        lookup = F.create_map(*[F.lit(x) for pair in CODES[name].items() for x in pair])
        return F.coalesce(lookup[raw[name]], F.lit("Unknown"))

    text = {c: F.coalesce(F.initcap(raw[c]), F.lit("Unknown")) for c in ("town", "district", "county")}
    return bronze.select(
        F.upper(F.regexp_replace(raw["transaction_id"], "[{}]", "")).alias("transaction_id"),
        # A bad value becomes null and fails a check
        raw["price"].try_cast("bigint").alias("price"),
        F.substring(raw["transfer_date"], 1, 10).try_cast("date").alias("transfer_date"),
        raw["postcode"].alias("postcode"),
        F.coalesce(F.split(raw["postcode"], " ")[0], F.lit("Unknown")).alias("postcode_district"),
        *[decode(c).alias(c) for c in CODES],
        *[raw[c].alias(c) for c in ("paon", "saon", "street", "locality")],
        *[text[c].alias(c) for c in text],
        # Blank means an addition
        F.coalesce(raw["record_status"], F.lit("A")).alias("record_status"),
        "load_month",
    ).withColumn("is_deleted", F.col("record_status") == "D")


def check_sales(sales):
    """List the rules each row breaks. A deletion only needs a valid id and status."""
    deleted = F.col("is_deleted")
    month_end = F.last_day(F.concat("load_month", F.lit("-01")).cast("date"))
    rules = {
        "transaction_id": F.col("transaction_id").rlike("^[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}$"),
        "record_status": F.col("record_status").isin("A", "C", "D"),
        "price": deleted | (F.col("price") > 0),
        "transfer_date": deleted | F.col("transfer_date").between(F.lit("1995-01-01").cast("date"), month_end),
        "property_type": deleted | (F.col("property_type") != "Unknown"),
    }
    failed = [F.when(~F.coalesce(ok, F.lit(False)), F.lit(name)) for name, ok in rules.items()]
    return sales.withColumn("failed_checks", F.array_compact(F.array(*failed)))


def one_row_per_sale(sales):
    """MERGE fails on duplicate ids. D beats C, C beats A."""
    order = Window.partitionBy("transaction_id").orderBy(F.desc("record_status"), F.desc("transfer_date"), F.desc("price"))
    return sales.withColumn("n", F.row_number().over(order)).where("n = 1").drop("n")


def check_reject_rate(rejected, total, limit):
    if total == 0:
        raise ValueError("The file has no rows.")
    if rejected / total > limit:
        raise ValueError(f"{rejected:,} of {total:,} rows failed the checks, over the {limit:.1%} limit. Nothing was loaded.")


def check_no_missed_month(last_loaded, load_month):
    """Each monthly file overwrites the last one, so a gap needs a full load."""
    count = lambda month: int(month[:4]) * 12 + int(month[5:7])
    if last_loaded is None:
        raise ValueError("Silver is empty. Run a full load first.")
    if count(load_month) - count(last_loaded) > 1:
        raise ValueError(f"Last load was {last_loaded}, so changes before {load_month} are missing. Run a full load.")


def merge_sales(spark, changes, path):
    from delta.tables import DeltaTable

    (DeltaTable.forPath(spark, path).alias("t")
        .merge(changes.alias("s"), "t.transaction_id = s.transaction_id")
        .whenMatchedUpdateAll("s.load_month >= t.load_month")
        .whenNotMatchedInsertAll()
        .execute())

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## Gold

# CELL ********************

LOCATION = ["county", "district", "town", "postcode_district"]
PROPERTY = ["property_type", "new_build", "tenure", "category"]


def dimension(sales, key, columns):
    # Hashed so keys survive a rebuild
    return sales.select(*columns).distinct().withColumn(key, F.xxhash64(*columns))


def date_dimension(spark, first_year, last_year):
    days = f"sequence(date'{first_year}-01-01', date'{last_year}-12-31')"
    return spark.sql(f"SELECT explode({days}) AS date").select(
        F.date_format("date", "yyyyMMdd").cast("int").alias("date_key"),
        "date",
        F.year("date").alias("year"),
        F.concat_ws(" Q", F.year("date"), F.quarter("date")).alias("quarter"),
        F.date_format("date", "yyyy-MM").alias("month"),
    )


def sale_fact(sales):
    return sales.select(
        "transaction_id",
        F.date_format("transfer_date", "yyyyMMdd").cast("int").alias("date_key"),
        F.xxhash64(*LOCATION).alias("location_key"),
        F.xxhash64(*PROPERTY).alias("property_key"),
        "price",
    )


def check_star(fact, dimensions, expected_rows):
    problems = []
    rows = fact.count()
    if rows != expected_rows:
        problems.append(f"fact_sale has {rows:,} rows, expected {expected_rows:,}")
    for key, table in dimensions.items():
        if table.groupBy(key).count().where("count > 1").limit(1).count():
            problems.append(f"{key} is repeated in its dimension")
        if fact.join(table, key, "left_anti").limit(1).count():
            problems.append(f"{key} has values missing from its dimension")
    if problems:
        raise ValueError("; ".join(problems))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
