"""Runs the notebooks on local Spark, with stand-ins for notebookutils and sempy."""
import os
import re
import shutil
import sys
import types
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

FABRIC = Path(__file__).parents[1] / "fabric"
SAMPLE = Path(__file__).parent / "sample"


def code_cells(notebook):
    text = (FABRIC / f"{notebook}.Notebook" / "notebook-content.py").read_text()
    parts = re.split(r"^# (METADATA|MARKDOWN|CELL|PARAMETERS CELL) \*{20}$", text, flags=re.M)
    return [(kind, body.strip()) for kind, body in zip(parts[1::2], parts[2::2]) if kind.endswith("CELL")]


def run_notebook(notebook, scope, stand_ins=None, **parameters):
    for kind, body in code_cells(notebook):
        if body.startswith("%run "):
            run_notebook(body.split()[1], scope)
            scope.update(stand_ins or {})
        else:
            exec(compile(body, notebook, "exec"), scope)
        if kind == "PARAMETERS CELL":
            scope.update(parameters)
    return scope


@pytest.fixture(scope="session")
def spark(request):
    builder = (SparkSession.builder.master("local[2]")
               .config("spark.sql.shuffle.partitions", 2).config("spark.ui.enabled", False)
               .config("spark.sql.ansi.enabled", False))  # as in Fabric Runtime 2.0
    if any("delta" in test.keywords for test in request.session.items):
        from delta import configure_spark_with_delta_pip

        builder = configure_spark_with_delta_pip(
            builder.config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
    session = builder.getOrCreate()
    yield session
    session.stop()


@pytest.fixture(scope="session")
def functions():
    return types.SimpleNamespace(**run_notebook("nb_00_functions", {}))


@pytest.fixture
def lakehouse(spark, tmp_path, monkeypatch):
    local = lambda path: path.removeprefix("file:")

    def copy(source, target):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy(local(source), target)

    fs = types.SimpleNamespace(exists=os.path.exists, rm=os.remove, cp=copy)
    refreshed = []
    sempy, fabric = types.ModuleType("sempy"), types.ModuleType("sempy.fabric")
    sempy.fabric, fabric.refresh_dataset = fabric, refreshed.append
    monkeypatch.setitem(sys.modules, "sempy", sempy)
    monkeypatch.setitem(sys.modules, "sempy.fabric", fabric)

    def run(notebook, **parameters):
        scope = {"spark": spark, "notebookutils": types.SimpleNamespace(fs=fs)}
        return run_notebook(notebook, scope, {"lakehouse_path": lambda: str(tmp_path)}, **parameters)

    def table(name):
        return spark.read.format("delta").load(f"{tmp_path}/Tables/{name}")

    return types.SimpleNamespace(run=run, table=table, refreshed=refreshed)
