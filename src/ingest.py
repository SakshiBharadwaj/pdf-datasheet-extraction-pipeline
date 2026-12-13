#!/usr/bin/env python3
"""Deterministic PDF datasheet ZIP -> provenance-rich Excel catalog.

No LLM, AI model, network request, or external inference service is used.
"""
from __future__ import annotations
import argparse
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber
from openpyxl.utils import get_column_letter

EXPECTED_HEADER = ["Spec type", "Attribute", "Value"]


def clean(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def parse_pdf(pdf_path: Path) -> tuple[dict, list[dict], list[dict]]:
    """Extract product identity/summary and each table value with page provenance."""
    specs: list[dict] = []
    qa: list[dict] = []
    with pdfplumber.open(pdf_path) as pdf:
        if not pdf.pages:
            raise ValueError(f"PDF has no pages: {pdf_path.name}")
        first_text = pdf.pages[0].extract_text() or ""
        lines = [clean(x) for x in first_text.splitlines() if clean(x)]
        product_name = lines[0] if lines else pdf_path.stem
        summary_lines = []
        for line in lines[1:]:
            if re.search(r"\bSpecifications\b", line, re.I):
                break
            summary_lines.append(line)
        summary = clean(" ".join(summary_lines))
        product = {
            "Product Name": product_name,
            "Summary (verbatim)": summary,
            "Source Datasheet": pdf_path.name,
            "Product Name Source Page": 1,
            "Summary Source Page": 1 if summary else "",
            "PDF Page Count": len(pdf.pages),
        }
        for page_num, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables() or []
            found_header = False
            for table_idx, table in enumerate(tables, start=1):
                for row_idx, row in enumerate(table, start=1):
                    cells = [clean(c) for c in (row or [])]
                    if len(cells) >= 3 and [x.lower() for x in cells[:3]] == [x.lower() for x in EXPECTED_HEADER]:
                        found_header = True
                        continue
                    if len(cells) < 3:
                        if any(cells):
                            qa.append({"Severity":"Review", "Product":product_name, "Source Datasheet":pdf_path.name,
                                       "Page":page_num, "Issue":"Table row has fewer than 3 cells",
                                       "Detail":repr(cells)})
                        continue
                    category, attribute, value = cells[:3]
                    if not (category and attribute and value):
                        if any(cells):
                            qa.append({"Severity":"Review", "Product":product_name, "Source Datasheet":pdf_path.name,
                                       "Page":page_num, "Issue":"Incomplete table row; not added to specifications",
                                       "Detail":repr(cells)})
                        continue
                    if category.lower() in {"spec type", "category"} and attribute.lower() == "attribute":
                        continue
                    specs.append({
                        "Product Name": product_name,
                        "Spec Category (source)": category,
                        "Attribute (source)": attribute,
                        "Value (verbatim)": value,
                        "Source Datasheet": pdf_path.name,
                        "Source Page": page_num,
                        "Table Number": table_idx,
                        "Row Number": row_idx,
                    })
            if not tables:
                qa.append({"Severity":"Review", "Product":product_name, "Source Datasheet":pdf_path.name,
                           "Page":page_num, "Issue":"No extractable table found on page",
                           "Detail":"Page may contain prose, a scanned table, or a non-tabular layout."})
            elif not found_header:
                qa.append({"Severity":"Review", "Product":product_name, "Source Datasheet":pdf_path.name,
                           "Page":page_num, "Issue":"Expected table header not detected",
                           "Detail":"Inspect this page; extraction may still have captured rows."})

    if not specs:
        qa.append({"Severity":"Error", "Product":product_name, "Source Datasheet":pdf_path.name,
                   "Page":"", "Issue":"No specifications extracted from PDF", "Detail":"Manual review required."})
    return product, specs, qa


def build_catalog(input_zip: Path, output_xlsx: Path) -> dict:
    products: list[dict] = []
    specs: list[dict] = []
    qa: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="datasheet_ingest_") as temp_dir:
        temp = Path(temp_dir)
        with zipfile.ZipFile(input_zip) as archive:
            pdf_members = [n for n in archive.namelist() if n.lower().endswith(".pdf") and not n.endswith("/")]
            if not pdf_members:
                raise ValueError("Input ZIP contains no PDF files")
            for member in sorted(pdf_members):
                # Extract only PDFs; never trust archive paths as filesystem destinations.
                pdf_path = temp / Path(member).name
                pdf_path.write_bytes(archive.read(member))
                product, product_specs, product_qa = parse_pdf(pdf_path)
                products.append(product)
                specs.extend(product_specs)
                qa.extend(product_qa)

    if len({p["Product Name"] for p in products}) != len(products):
        qa.append({"Severity":"Review", "Product":"", "Source Datasheet":"", "Page":"",
                   "Issue":"Duplicate product names detected", "Detail":"Review product identity before publishing."})
    for row in specs:
        if not row["Source Datasheet"] or not row["Source Page"]:
            qa.append({"Severity":"Error", "Product":row["Product Name"], "Source Datasheet":row["Source Datasheet"],
                       "Page":row["Source Page"], "Issue":"Missing provenance", "Detail":row["Attribute (source)"]})

    spec_df = pd.DataFrame(specs)
    product_df = pd.DataFrame(products)
    qa_df = pd.DataFrame(qa, columns=["Severity","Product","Source Datasheet","Page","Issue","Detail"])
    # Audit sheet is derived from the extracted catalog; it does not infer missing specifications.
    audit_rows = []
    if not spec_df.empty:
        lifecycle = spec_df[spec_df["Attribute (source)"].str.casefold().eq("lifecycle status")]
        for _, row in lifecycle.iterrows():
            if row["Value (verbatim)"].strip().casefold() in {"eol", "end of life", "discontinued"}:
                audit_rows.append({"Review Type":"Lifecycle warning", "Product":row["Product Name"],
                                   "Finding":f"Lifecycle status: {row['Value (verbatim)']}",
                                   "Source Datasheet":row["Source Datasheet"], "Source Page":row["Source Page"]})
        for _, row in spec_df[spec_df["Attribute (source)"].str.contains("Max AI Performance", case=False, na=False)].iterrows():
            audit_rows.append({"Review Type":"Performance comparability", "Product":row["Product Name"],
                               "Finding":f"Do not compare without checking metric basis/mode: {row['Value (verbatim)']}",
                               "Source Datasheet":row["Source Datasheet"], "Source Page":row["Source Page"]})
    # Cross-check summary prose against structured performance rows without rewriting either source.
    for product in products:
        summary = product.get("Summary (verbatim)", "")
        product_specs = [r for r in specs if r["Product Name"] == product["Product Name"]]
        performance_rows = [r for r in product_specs if "max ai performance" in r["Attribute (source)"].casefold()]
        summary_tops = re.findall(r"[0-9][0-9,]*(?:\.[0-9]+)?\s*TOPS", summary, flags=re.I)
        has_mode_qualified = any("super mode" in r["Attribute (source)"].casefold() for r in performance_rows)
        has_unqualified_base = any("super mode" not in r["Attribute (source)"].casefold() for r in performance_rows)
        if summary_tops and has_mode_qualified and has_unqualified_base:
            audit_rows.append({"Review Type":"Summary/table interpretation", "Product":product["Product Name"],
                               "Finding":f"Summary mentions {', '.join(summary_tops)}; consult table rows for the explicit operating mode.",
                               "Source Datasheet":product["Source Datasheet"], "Source Page":1})
    audit_df = pd.DataFrame(audit_rows, columns=["Review Type","Product","Finding","Source Datasheet","Source Page"])
    summary_df = pd.DataFrame([
        {"Metric":"PDFs processed", "Value":len(products)},
        {"Metric":"Products extracted", "Value":len(products)},
        {"Metric":"Specification records", "Value":len(specs)},
        {"Metric":"QA issues", "Value":len(qa)},
        {"Metric":"Records with source file and page", "Value":sum(bool(x.get("Source Datasheet")) and bool(x.get("Source Page")) for x in specs)},
    ])
    output_xlsx.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_xlsx, engine="openpyxl") as writer:
        product_df.to_excel(writer, sheet_name="Product Index", index=False)
        spec_df.to_excel(writer, sheet_name="Specifications", index=False)
        summary_df.to_excel(writer, sheet_name="Run Summary", index=False)
        audit_df.to_excel(writer, sheet_name="Review Flags", index=False)
        qa_df.to_excel(writer, sheet_name="Extraction QA", index=False)
        for ws in writer.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                max_len = max((len(str(c.value)) if c.value is not None else 0) for c in col)
                ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(max_len + 2, 12), 52)
    return {"pdfs":len(products), "products":len(products), "specifications":len(specs), "qa_issues":len(qa),
            "output":str(output_xlsx)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a sourced Excel catalog from a ZIP of PDF datasheets.")
    parser.add_argument("--input", required=True, type=Path, help="ZIP file containing PDF datasheets")
    parser.add_argument("--output", required=True, type=Path, help="Output .xlsx path")
    args = parser.parse_args()
    result = build_catalog(args.input, args.output)
    print("Catalog build complete:")
    for key, value in result.items():
        print(f"  {key}: {value}")

if __name__ == "__main__":
    main()
