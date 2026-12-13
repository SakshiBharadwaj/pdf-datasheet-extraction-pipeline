from pathlib import Path
import sys
import zipfile

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ingest import SUMMARY_TOPS_RE, build_catalog, clean, parse_pdf

WORKBOOK = ROOT / "output" / "nvidia_product_catalog.xlsx"


def test_generated_workbook_has_expected_sheets():
    assert WORKBOOK.exists(), "Run src/ingest.py with the supplied ZIP first"
    assert pd.ExcelFile(WORKBOOK).sheet_names == [
        "Product Index", "Specifications", "Run Summary", "Review Flags", "Extraction QA"
    ]


def test_all_specification_rows_have_provenance():
    specs = pd.read_excel(WORKBOOK, sheet_name="Specifications")
    assert len(specs) == 466
    assert specs["Product Name"].nunique() == 20
    assert specs["Source Datasheet"].notna().all()
    assert specs["Source Page"].notna().all()
    assert (specs["Source Page"] >= 1).all()


def test_known_ambiguous_and_lifecycle_values_are_preserved():
    specs = pd.read_excel(WORKBOOK, sheet_name="Specifications")
    aetina = specs[specs["Product Name"].eq("AIB-MN33-S1")]
    performance = aetina[aetina["Attribute (source)"].str.contains("Max AI Performance", case=False)]
    assert set(performance["Value (verbatim)"]) == {"70 TOPS", "117 TOPS"}
    eol = specs[specs["Attribute (source)"].str.casefold().eq("lifecycle status")]
    eol_names = set(eol.loc[eol["Value (verbatim)"].eq("EOL"), "Product Name"])
    assert {"Jetson TX2", "NRU-120S", "reComputer Industrial J2012"}.issubset(eol_names)


def test_pipeline_rebuilds_catalog_from_available_source_pdfs(tmp_path):
    pdfs = sorted(ROOT.glob("*.pdf"))
    if not pdfs:
        pytest.skip("Source PDFs are not included; provide the datasheet ZIP for an integration run")
    input_zip = tmp_path / "source_datasheets.zip"
    with zipfile.ZipFile(input_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for pdf in pdfs:
            archive.write(pdf, arcname=pdf.name)
    output = tmp_path / "rebuilt_catalog.xlsx"
    result = build_catalog(input_zip, output)
    assert result["pdfs"] == 20
    assert result["products"] == 20
    assert result["specifications"] == 466
    assert result["qa_issues"] == 0
    assert pd.ExcelFile(output).sheet_names == [
        "Product Index", "Specifications", "Run Summary", "Review Flags", "Extraction QA"
    ]


def test_unrecognized_table_is_not_misclassified_as_specifications(tmp_path, monkeypatch):
    class Page:
        def extract_text(self):
            return "Example Product\nA short description"
        def extract_tables(self):
            return [[["Feature", "Description", "Notes"], ["Ethernet", "4 ports", "RJ45"]]]
    class Pdf:
        pages = [Page()]
        def __enter__(self): return self
        def __exit__(self, *args): return False
    monkeypatch.setattr("src.ingest.pdfplumber.open", lambda _path: Pdf())
    _, specs, qa = parse_pdf(tmp_path / "example.pdf")
    assert specs == []
    assert any("expected specification header not detected" in x["Issue"] for x in qa)
    assert any(x["Issue"] == "No specifications extracted from PDF" for x in qa)


def test_incomplete_rows_are_flagged_not_added(tmp_path, monkeypatch):
    class Page:
        def extract_text(self): return "Example Product\nDescription"
        def extract_tables(self):
            return [[["Spec type", "Attribute", "Value"], ["Memory", "Capacity", "16 GB"],
                     ["Storage", "Capacity", ""]]]
    class Pdf:
        pages = [Page()]
        def __enter__(self): return self
        def __exit__(self, *args): return False
    monkeypatch.setattr("src.ingest.pdfplumber.open", lambda _path: Pdf())
    _, specs, qa = parse_pdf(tmp_path / "example.pdf")
    assert len(specs) == 1
    assert specs[0]["Value (verbatim)"] == "16 GB"
    assert any(x["Issue"] == "Incomplete specification row; not added to catalog" for x in qa)


def test_corrupt_and_empty_pdfs_are_reported_without_crashing(tmp_path):
    for filename, payload in [("broken.pdf", b"not a PDF"), ("empty.pdf", b"")]:
        archive_path = tmp_path / f"{filename}.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr(filename, payload)
        output = tmp_path / f"{filename}.xlsx"
        result = build_catalog(archive_path, output)
        assert result["pdfs"] == 1
        assert result["specifications"] == 0
        qa = pd.read_excel(output, sheet_name="Extraction QA")
        assert "PDF could not be parsed" in set(qa["Issue"])
        assert "No specifications extracted from PDF" in set(qa["Issue"])


def test_duplicate_pdf_basenames_fail_before_extraction(tmp_path):
    archive_path = tmp_path / "duplicates.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("vendor_a/product.pdf", b"one")
        archive.writestr("vendor_b/PRODUCT.PDF", b"two")
    with pytest.raises(ValueError, match="Duplicate PDF basenames"):
        build_catalog(archive_path, tmp_path / "catalog.xlsx")


def test_clean_collapses_whitespace_without_changing_source_words():
    assert clean("A  \n B\t C") == "A B C"


def test_summary_tops_regex_does_not_capture_int8_precision_suffix():
    summary = "up to 200 INT8 TOPS (sparse), 8-core Cortex-A78AE"
    assert SUMMARY_TOPS_RE.findall(summary) == ["200 INT8 TOPS"]
