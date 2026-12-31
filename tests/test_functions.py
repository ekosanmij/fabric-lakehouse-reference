from datetime import date

import pytest
from conftest import SAMPLE

GOOD = dict(
    transaction_id="{0000000a-0000-0000-0000-000000000001}", price="250000", transfer_date="2026-11-06 00:00",
    postcode="ZZ1 1AA", property_type="D", new_build="N", tenure="F", paon="1", saon="", street="EXAMPLE STREET",
    locality="", town="SAMPLETON", district="NORTH SAMPLE", county="SAMPLESHIRE", category="A", record_status="A",
    load_month="2026-12",
)


@pytest.fixture
def sales(spark, functions):
    def build(*changes):
        rows = [{**GOOD, **change} for change in changes or [{}]]
        schema = ", ".join(f"{c} STRING" for c in [*functions.COLUMNS, "load_month"])
        return functions.type_sales(spark.createDataFrame(rows, schema))
    return build


def test_types_and_codes(sales):
    row = sales().first()
    assert row.transaction_id == "0000000A-0000-0000-0000-000000000001"
    assert (row.price, row.transfer_date) == (250000, date(2026, 11, 6))
    assert (row.property_type, row.new_build, row.tenure, row.category) == ("Detached", "Established", "Freehold", "Standard")
    assert (row.postcode_district, row.town, row.saon, row.is_deleted) == ("ZZ1", "Sampleton", None, False)


def test_blanks_become_unknown_not_null(sales):
    row = sales(dict(postcode="", tenure="U", locality="", county="", record_status="")).first()
    assert (row.postcode_district, row.tenure, row.county, row.record_status) == ("Unknown", "Unknown", "Unknown", "A")


@pytest.mark.parametrize("change, failed", [
    ({}, []),
    (dict(price="12O000"), ["price"]),
    (dict(price="250000.50"), ["price"]),
    (dict(price="0"), ["price"]),
    (dict(transfer_date="2026-13-01 00:00"), ["transfer_date"]),
    (dict(transfer_date="1994-12-31 00:00"), ["transfer_date"]),
    (dict(transfer_date="2027-01-01 00:00"), ["transfer_date"]),
    (dict(transaction_id="abc", property_type="X"), ["transaction_id", "property_type"]),
    (dict(record_status="Z"), ["record_status"]),
    (dict(record_status="D", price="", transfer_date="", property_type=""), []),
])
def test_checks(sales, functions, change, failed):
    assert functions.check_sales(sales(change)).first().failed_checks == failed


def test_a_deletion_wins_over_other_rows_for_the_same_sale(sales, functions):
    rows = functions.one_row_per_sale(sales({}, dict(record_status="D"), dict(record_status="C"))).collect()
    assert [r.record_status for r in rows] == ["D"]


def test_reject_rate(functions):
    functions.check_reject_rate(1, 100, 0.01)
    with pytest.raises(ValueError, match="2 of 100"):
        functions.check_reject_rate(2, 100, 0.01)
    with pytest.raises(ValueError, match="no rows"):
        functions.check_reject_rate(0, 0, 0.01)


def test_missed_month(functions):
    for month in ("2026-11", "2026-12", "2027-01"):
        functions.check_no_missed_month("2026-12", month)
    with pytest.raises(ValueError, match="Run a full load"):
        functions.check_no_missed_month("2026-12", "2027-02")
    with pytest.raises(ValueError, match="Silver is empty"):
        functions.check_no_missed_month(None, "2026-12")


def test_star(spark, functions, sales):
    silver = sales({}, dict(transaction_id="{0000000a-0000-0000-0000-000000000002}", postcode="", property_type="F"))
    fact = functions.sale_fact(silver)
    dates = functions.date_dimension(spark, 2026, 2026)
    dimensions = {
        "date_key": dates,
        "location_key": functions.dimension(silver, "location_key", functions.LOCATION),
        "property_key": functions.dimension(silver, "property_key", functions.PROPERTY),
    }
    assert dates.count() == 365
    assert dates.where("date_key = 20261106").first().asDict() == {
        "date_key": 20261106, "date": date(2026, 11, 6), "year": 2026, "quarter": "2026 Q4", "month": "2026-11"}
    functions.check_star(fact, dimensions, 2)

    with pytest.raises(ValueError, match="expected 3"):
        functions.check_star(fact, dimensions, 3)
    with pytest.raises(ValueError, match="location_key has values missing"):
        functions.check_star(fact, {**dimensions, "location_key": dimensions["location_key"].limit(1)}, 2)
    with pytest.raises(ValueError, match="property_key is repeated"):
        functions.check_star(fact, {"property_key": dimensions["property_key"].union(dimensions["property_key"])}, 2)


def test_sample_files_have_the_real_column_count(functions):
    import csv
    for path in SAMPLE.rglob("*.csv"):
        assert {len(row) for row in csv.reader(path.open())} == {len(functions.COLUMNS)}, path
