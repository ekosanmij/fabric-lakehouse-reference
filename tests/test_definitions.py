import json
import re

import pytest
from conftest import FABRIC, code_cells

ITEMS = {json.loads(p.read_text())["config"]["logicalId"]: p.parent.name for p in FABRIC.glob("*/.platform")}
MODEL = FABRIC / "sm_property.SemanticModel" / "definition"
TYPES = {"bigint": "int64", "int": "int64", "string": "string", "date": "dateTime"}


def test_every_item_has_its_own_id_and_matching_name():
    platforms = [json.loads(p.read_text())["metadata"] | {"folder": p.parent.name} for p in FABRIC.glob("*/.platform")]
    assert len(ITEMS) == len(platforms) == len(list(FABRIC.iterdir()))
    assert all(p["folder"] == f"{p['displayName']}.{p['type']}" for p in platforms)


@pytest.mark.parametrize("pipeline", ["pl_load", "pl_maintain"])
def test_pipelines_call_real_notebooks_with_real_parameters(pipeline):
    content = json.loads((FABRIC / f"{pipeline}.DataPipeline" / "pipeline-content.json").read_text())
    for activity in content["properties"]["activities"]:
        notebook = ITEMS[activity["typeProperties"]["notebookId"]].removesuffix(".Notebook")
        declared = {name for kind, body in code_cells(notebook) if kind == "PARAMETERS CELL"
                    for name in re.findall(r"^(\w+) =", body, flags=re.M)}
        assert set(activity["typeProperties"].get("parameters", {})) <= declared, notebook


def model_tables():
    for path in (MODEL / "tables").glob("*.tmdl"):
        text = path.read_text()
        columns = re.findall(r"^\tcolumn (?:'(.+?)'|(\S+))\n\t\tdataType: (\w+)(?:\n\t\t.+)*?\n\t\tsourceColumn: (\w+)", text, flags=re.M)
        measures = re.findall(r"^\tmeasure (?:'(.+?)'|(\S+)) =", text, flags=re.M)
        yield (path.stem, re.search(r"entityName: (\w+)", text)[1],
               {a or b: (source, kind) for a, b, kind, source in columns}, {a or b for a, b in measures})


def test_model_columns_exist_in_gold_with_the_right_type(spark, functions):
    silver = functions.type_sales(spark.createDataFrame([], ", ".join(f"{c} STRING" for c in [*functions.COLUMNS, "load_month"])))
    gold = {
        "dim_date": functions.date_dimension(spark, 2026, 2026),
        "dim_location": functions.dimension(silver, "location_key", functions.LOCATION),
        "dim_property": functions.dimension(silver, "property_key", functions.PROPERTY),
        "fact_sale": functions.sale_fact(silver),
    }
    tables = list(model_tables())
    assert {entity for _, entity, _, _ in tables} == set(gold)
    for _, entity, columns, _ in tables:
        actual = dict(gold[entity].dtypes)
        assert columns and {source: kind for source, kind in columns.values()} == {
            source: TYPES[actual[source]] for source, _ in columns.values()}, entity


def test_measures_relationships_and_visuals_use_real_fields():
    fields = {(table, name) for table, _, columns, measures in model_tables() for name in {*columns, *measures}}
    measures = {name for *_, names in model_tables() for name in names}
    dax = "\n".join(re.findall(r"^\tmeasure .+", "\n".join(p.read_text() for p in (MODEL / "tables").glob("*.tmdl")), flags=re.M))
    used = set(re.findall(r"'?(\w+)'?\[([^\]]+)\]", dax))
    used |= set(re.findall(r"Column: (\w+)\.(\w+)", (MODEL / "relationships.tmdl").read_text()))
    for path in FABRIC.glob("rp_property.Report/**/visual.json"):
        used |= set(re.findall(r'"Entity": "(\w+)"\s*\}\s*\},\s*"Property": "([^"]+)"', path.read_text()))
    assert len(used) > 10 and used <= fields
    assert set(re.findall(r"(?<![\w'])\[([^\]]+)\]", dax)) <= measures
