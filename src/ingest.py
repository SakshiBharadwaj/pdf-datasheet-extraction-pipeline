#!/usr/bin/env python3
"""Deterministic PDF datasheet ZIP -> provenance-rich Excel catalog; no AI/network calls."""
from __future__ import annotations
import argparse
import re
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import pandas as pd
import pdfplumber
from openpyxl.utils import get_column_letter

EXPECTED_HEADER = ["Spec type", "Attribute", "Value"]
QA_COLUMNS = ["Severity", "Product", "Source Datasheet", "Page", "Issue", "Detail"]
SUMMARY_TOPS_RE = re.compile(
    r"(?<![A-Za-z0-9])[0-9][0-9,]*(?:\.[0-9]+)?(?:\s+(?:INT8|FP4|FP8))?\s+TOPS\b",
    re.I,
)


def clean(value: Any) -> str:
    """Normalize whitespace while preserving source wording, numbers, and units."""
    return re.sub(r"\s+", " ", str(value)).strip() if value is not None else ""


def qa_row(severity, product, source, page, issue, detail):
    return {"Severity": severity, "Product": product, "Source Datasheet": source,
            "Page": page, "Issue": issue, "Detail": detail}


def parse_pdf(pdf_path: Path) -> tuple[dict, list[dict], list[dict]]:
    """Extract specification rows only from tables with the expected three-column header."""
    specs, qa = [], []
    product_name = pdf_path.stem
    try:
        with pdfplumber.open(pdf_path) as pdf:
            if not pdf.pages:
                raise ValueError("PDF contains no pages")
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
                "Product Name": product_name, "Summary (verbatim)": summary,
                "Source Datasheet": pdf_path.name, "Product Name Source Page": 1,
                "Summary Source Page": 1 if summary else "", "PDF Page Count": len(pdf.pages),
            }
            for page_num, page in enumerate(pdf.pages, 1):
                tables = page.extract_tables() or []
                recognized = 0
                for table_idx, table in enumerate(tables, 1):
                    rows = table or []
                    header_idx = next((i for i, row in enumerate(rows)
                        if len(row or []) >= 3 and
                        [clean(x).casefold() for x in (row or [])[:3]] ==
                        [x.casefold() for x in EXPECTED_HEADER]), None)
                    if header_idx is None:
                        if any(any(clean(c) for c in (row or [])) for row in rows):
                            qa.append(qa_row("Review", product_name, pdf_path.name, page_num,
                                "Table ignored: expected specification header not detected",
                                f"Table {table_idx}; expected first three columns: {', '.join(EXPECTED_HEADER)}"))
                        continue
                    recognized += 1
                    for row_idx, row in enumerate(rows[header_idx + 1:], header_idx + 2):
                        cells = [clean(c) for c in (row or [])]
                        if not any(cells):
                            continue
                        if len(cells) < 3:
                            qa.append(qa_row("Review", product_name, pdf_path.name, page_num,
                                "Specification row has fewer than 3 cells",
                                f"Table {table_idx}, row {row_idx}: {cells!r}"))
                            continue
                        category, attribute, value = cells[:3]
                        if not (category and attribute and value):
                            qa.append(qa_row("Review", product_name, pdf_path.name, page_num,
                                "Incomplete specification row; not added to catalog",
                                f"Table {table_idx}, row {row_idx}: {cells!r}"))
                            continue
                        specs.append({
                            "Product Name": product_name, "Spec Category (source)": category,
                            "Attribute (source)": attribute, "Value (verbatim)": value,
                            "Source Datasheet": pdf_path.name, "Source Page": page_num,
                            "Table Number": table_idx, "Row Number": row_idx,
                        })
                if not tables:
                    qa.append(qa_row("Review", product_name, pdf_path.name, page_num,
                        "No extractable table found on page",
                        "Page may contain prose, a scanned table, or a non-tabular layout."))
                elif recognized == 0 and not any(
                    x["Source Datasheet"] == pdf_path.name and x["Page"] == page_num and
                    x["Issue"] == "Table ignored: expected specification header not detected"
                    for x in qa):
                    qa.append(qa_row("Review", product_name, pdf_path.name, page_num,
                        "No recognized specification table found",
                        "Inspect the page; no rows were treated as specifications."))
    except Exception as exc:
        product = {"Product Name": product_name, "Summary (verbatim)": "",
                   "Source Datasheet": pdf_path.name, "Product Name Source Page": "",
                   "Summary Source Page": "", "PDF Page Count": 0}
        qa.append(qa_row("Error", product_name, pdf_path.name, "",
                         "PDF could not be parsed", f"{type(exc).__name__}: {exc}"))
        qa.append(qa_row("Error", product_name, pdf_path.name, "",
                         "No specifications extracted from PDF", "Manual review required."))
        return product, [], qa
    if not specs:
        qa.append(qa_row("Error", product_name, pdf_path.name, "",
                         "No specifications extracted from PDF", "Manual review required."))
    return product, specs, qa


def build_catalog(input_zip: Path, output_xlsx: Path) -> dict:
    products, specs, qa = [], [], []
    with zipfile.ZipFile(input_zip) as archive:
        members = [n for n in archive.namelist() if n.lower().endswith(".pdf") and not n.endswith("/")]
        if not members:
            raise ValueError("Input ZIP contains no PDF files")
        basenames = {}
        collisions = []
        for member in members:
            name = PurePosixPath(member).name
            key = name.casefold()
            if key in basenames:
                collisions.append((basenames[key], member))
            else:
                basenames[key] = member
        if collisions:
            detail = "; ".join(f"{a!r} conflicts with {b!r}" for a, b in collisions)
            raise ValueError(f"Duplicate PDF basenames in ZIP: {detail}")
        bad_member = archive.testzip()
        if bad_member:
            raise ValueError(f"ZIP integrity check failed for member: {bad_member}")
        with tempfile.TemporaryDirectory(prefix="datasheet_ingest_") as temp_dir:
            temp = Path(temp_dir)
            for member in sorted(members):
                pdf_path = temp / PurePosixPath(member).name
                pdf_path.write_bytes(archive.read(member))
                product, rows, warnings = parse_pdf(pdf_path)
                products.append(product)
                specs.extend(rows)
                qa.extend(warnings)

    if len({p["Product Name"] for p in products}) != len(products):
        qa.append(qa_row("Review", "", "", "", "Duplicate product names detected",
                         "Review product identity before publishing."))
    for row in specs:
        if not row["Source Datasheet"] or not row["Source Page"]:
            qa.append(qa_row("Error", row["Product Name"], row["Source Datasheet"],
                             row["Source Page"], "Missing provenance", row["Attribute (source)"]))

    spec_df, product_df = pd.DataFrame(specs), pd.DataFrame(products)
    qa_df = pd.DataFrame(qa, columns=QA_COLUMNS)
    audit_rows = []
    if not spec_df.empty:
        lifecycle = spec_df[spec_df["Attribute (source)"].str.casefold().eq("lifecycle status")]
        for _, row in lifecycle.iterrows():
            if row["Value (verbatim)"].strip().casefold() in {"eol", "end of life", "discontinued"}:
                audit_rows.append({"Review Type": "Lifecycle warning", "Product": row["Product Name"],
                    "Finding": f"Lifecycle status: {row['Value (verbatim)']}",
                    "Source Datasheet": row["Source Datasheet"], "Source Page": row["Source Page"]})
        perf = spec_df[spec_df["Attribute (source)"].str.contains("Max AI Performance", case=False, na=False)]
        for _, row in perf.iterrows():
            audit_rows.append({"Review Type": "Performance comparability", "Product": row["Product Name"],
                "Finding": f"Do not compare without checking metric basis/mode: {row['Value (verbatim)']}",
                "Source Datasheet": row["Source Datasheet"], "Source Page": row["Source Page"]})
    for product in products:
        rows = [r for r in specs if r["Product Name"] == product["Product Name"]]
        perf = [r for r in rows if "max ai performance" in r["Attribute (source)"].casefold()]
        tops = SUMMARY_TOPS_RE.findall(product.get("Summary (verbatim)", ""))
        qualified = any("super mode" in r["Attribute (source)"].casefold() for r in perf)
        unqualified = any("super mode" not in r["Attribute (source)"].casefold() for r in perf)
        if tops and qualified and unqualified:
            audit_rows.append({"Review Type": "Summary/table interpretation", "Product": product["Product Name"],
                "Finding": f"Summary mentions {', '.join(tops)}; consult table rows for the explicit operating mode.",
                "Source Datasheet": product["Source Datasheet"], "Source Page": 1})
    audit_df = pd.DataFrame(audit_rows, columns=["Review Type", "Product", "Finding", "Source Datasheet", "Source Page"])
    summary_df = pd.DataFrame([
        {"Metric": "PDFs processed", "Value": len(products)},
        {"Metric": "Products extracted", "Value": len(products)},
        {"Metric": "Specification records", "Value": len(specs)},
        {"Metric": "QA issues", "Value": len(qa)},
        {"Metric": "Records with source file and page",
         "Value": sum(bool(x.get("Source Datasheet")) and bool(x.get("Source Page")) for x in specs)},
    ])
    output_xlsx.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_xlsx, engine="openpyxl") as writer:
        for frame, sheet in [(product_df, "Product Index"), (spec_df, "Specifications"),
                             (summary_df, "Run Summary"), (audit_df, "Review Flags"),
                             (qa_df, "Extraction QA")]:
            frame.to_excel(writer, sheet_name=sheet, index=False)
        for ws in writer.book.worksheets:
            ws.freeze_panes = "A2"
            if ws.max_row > 1 and ws.max_column:
                ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                max_len = max((len(str(c.value)) if c.value is not None else 0) for c in col)
                ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(max_len + 2, 12), 52)
    return {"pdfs": len(products), "products": len(products), "specifications": len(specs),
            "qa_issues": len(qa), "output": str(output_xlsx)}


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
