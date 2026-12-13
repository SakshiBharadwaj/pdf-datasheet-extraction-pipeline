from pathlib import Path
import sys
import zipfile

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ingest import build_catalog

WORKBOOK = ROOT / "output" / "nvidia_product_catalog.xlsx"


def test_generated_workbook_has_expected_sheets():
    assert WORKBOOK.exists(), "Run src/ingest.py with the supplied ZIP first"
    xls = pd.ExcelFile(WORKBOOK)
    assert xls.sheet_names == [
        "Product Index", "Specifications", "Run Summary", "Review Flags", "Extraction QA"
    ]


def test_all_specification_rows_have_provenance():
    specs = pd.read_excel(WORKBOOK, sheet_name="Specifications")
    assert len(specs) == 466
    assert specs["Product Name"].nunique() == 20
    assert specs["Source Datasheet"].notna().all()
    assert specs["Source Page"].notna().all()


def test_known_ambiguous_and_lifecycle_values_are_preserved():
    specs = pd.read_excel(WORKBOOK, sheet_name="Specifications")
    aetina = specs[specs["Product Name"].eq("AIB-MN33-S1")]
    performance = aetina[aetina["Attribute (source)"].str.contains("Max AI Performance", case=False)]
    assert set(performance["Value (verbatim)"]) == {"70 TOPS", "117 TOPS"}
    eol = specs[specs["Attribute (source)"].str.casefold().eq("lifecycle status")]
    eol_names = set(eol.loc[eol["Value (verbatim)"].eq("EOL"), "Product Name"])
    assert {"Jetson TX2", "NRU-120S", "reComputer Industrial J2012"}.issubset(eol_names)


def test_pipeline_rebuilds_catalog_from_available_source_pdfs(tmp_path):
    """Exercise the real ZIP-to-XLSX path, not only the checked-in workbook."""
    source_dir = ROOT / "datasheets"
    pdfs = sorted(source_dir.glob("*.pdf")) if source_dir.is_dir() else sorted(ROOT.glob("*.pdf"))
    if not pdfs:
        pytest.skip("Source PDFs are not included; provide the datasheet ZIP for an integration run")

    input_zip = tmp_path / "source_datasheets.zip"
    with zipfile.ZipFile(input_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for pdf in pdfs:
            archive.write(pdf, arcname=pdf.name)

    output_xlsx = tmp_path / "rebuilt_catalog.xlsx"
    result = build_catalog(input_zip, output_xlsx)

    assert result["pdfs"] == 20
    assert result["products"] == 20
    assert result["specifications"] == 466
    assert result["qa_issues"] == 0
    rebuilt = pd.ExcelFile(output_xlsx)
    assert rebuilt.sheet_names == [
        "Product Index", "Specifications", "Run Summary", "Review Flags", "Extraction QA"
    ]
