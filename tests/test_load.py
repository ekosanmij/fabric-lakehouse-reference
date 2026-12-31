import functools
import http.server
import threading

import pytest
from conftest import SAMPLE

pytestmark = pytest.mark.delta


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    server = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Quiet, directory=SAMPLE))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://localhost:{server.server_port}"
    server.shutdown()


@pytest.fixture
def load(lakehouse, site):
    def run(month, load_type="change", max_reject_rate=0.2):
        which = dict(load_month=month, load_type=load_type)
        lakehouse.run("nb_01_land", base_url=f"{site}/{month}", **which)
        lakehouse.run("nb_02_bronze", **which)
        lakehouse.run("nb_03_silver", max_reject_rate=max_reject_rate, **which)
        lakehouse.run("nb_04_gold")
    return run


def prices(lakehouse):
    return {row.transaction_id[-2:]: row.price for row in lakehouse.table("gold/fact_sale").collect()}


FULL = {"01": 250000, "02": 180000, "03": 140000, "04": 210000, "05": 90000}
DECEMBER = {"01": 255000, "03": 140000, "04": 210000, "05": 90000, "08": 325000}
JANUARY = {**DECEMBER, "08": 320000, "09": 199950}


def test_full_load_then_two_months(lakehouse, load):
    load("2026-11", "full")
    assert prices(lakehouse) == FULL
    rejected = lakehouse.table("silver/price_paid_rejected").collect()
    assert [(r.transaction_id[-2:], r.failed_checks) for r in rejected] == [("06", ["price"])]

    load("2026-12")
    assert prices(lakehouse) == DECEMBER
    load("2027-01")
    assert prices(lakehouse) == JANUARY

    # Rerun an old month
    load("2026-12")
    load("2027-01")
    assert prices(lakehouse) == JANUARY
    assert lakehouse.table("bronze/price_paid").count() == 6 + 4 + 2
    assert lakehouse.refreshed == ["sm_property"] * 5

    lakehouse.run("nb_05_maintain")
    assert prices(lakehouse) == JANUARY


def test_a_bad_file_leaves_silver_alone(lakehouse, load):
    load("2026-11", "full")
    with pytest.raises(ValueError, match="Nothing was loaded"):
        load("2026-11", "full", max_reject_rate=0.01)
    assert prices(lakehouse) == FULL


def test_a_missed_month_stops_the_load(lakehouse, load):
    load("2026-11", "full")
    with pytest.raises(ValueError, match="Run a full load"):
        load("2027-01")
    assert prices(lakehouse) == FULL
