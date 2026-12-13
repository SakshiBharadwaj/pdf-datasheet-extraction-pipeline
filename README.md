# NVIDIA Marketplace — PDF-to-Excel Product Catalog

A deterministic Python pipeline that processes the 20 supplied NVIDIA/partner datasheets and generates a provenance-rich Excel catalog. **The ingestion path makes no LLM, AI-model, external API, or network calls.**

## Deliverables

- `output/nvidia_product_catalog.xlsx` — generated workbook containing 20 products and 466 specification records.
- `src/ingest.py` — ZIP-to-Excel ingestion pipeline.
- `tests/test_catalog.py` — workbook integrity, provenance, edge-case, and end-to-end generation tests.
- `requirements.txt` — Python dependencies.
- `demo_pack/` — prospect-demo guidance and Loom talking points.

The 20 source PDFs are included in the repository root for this assignment. The pipeline accepts ZIP members in nested folders and does not require a particular internal directory structure.

## Quick start

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt

python src/ingest.py \\
  --input fde-datasheets.zip \\
  --output output/nvidia_product_catalog.xlsx

pytest -q
```

The supplied ZIP can contain PDFs in nested folders. The script discovers PDF members, extracts each to a temporary directory, and removes temporary files after processing. It does not modify the ZIP.

## Workflow

```mermaid
flowchart TD
    A[Input ZIP] --> B[Enumerate PDF members]
    B --> C[Extract PDFs to temporary workspace]
    C --> D[pdfplumber: extract page text and tables]
    D --> E[Clean whitespace; retain source labels and values]
    E --> F[Attach product, source file, page, table and row]
    F --> G[Build Product Index]
    F --> H[Build Specifications]
    F --> I[Build Run Summary, Review Flags and Extraction QA]
    G --> J[Excel workbook]
    H --> J
    I --> J
```

## Workbook structure

The workbook contains five sheets:

1. **Product Index** — one row per source PDF/product, including first-page title and summary text (whitespace-normalized), source filename, page provenance and PDF page count.
2. **Specifications** — long-form specification records. Each row retains the product name, source category, original attribute label, source value (whitespace-normalized), source datasheet, page, table number and row number.
3. **Run Summary** — counts for PDFs, products, specification records, QA issues and records with source/page provenance.
4. **Review Flags** — human-review prompts for lifecycle status, AI-performance comparability and summary/table interpretation.
5. **Extraction QA** — structural extraction warnings and errors. An empty sheet means the configured structural checks did not detect a problem; it does not certify semantic correctness.

### Why a long-form specification table?

The inputs describe different product types: modules, developer kits, board kits and complete industrial systems. Their attributes are not uniform. A wide schema would be sparse and could imply that a missing field means zero or unsupported. The long-form design stores only values actually present in a source table and retains repeated attributes as separate records. Missing values are not inferred from a related product or module.

## Extraction approach and limitations

- Uses `pdfplumber` for machine-readable PDF text and table extraction.
- Recognizes the supplied three-column table convention: `Spec type`, `Attribute`, `Value`.
- Does not use OCR, an LLM, an AI model, external APIs or network calls.
- Normalizes whitespace while preserving source wording, labels, numbers and units. Fields labelled “verbatim” preserve lexical content, not original line breaks, spacing or visual formatting.
- Extracts rows only from tables whose first three cells match the expected `Spec type`, `Attribute`, `Value` header. Unrecognized tables are excluded and written to Extraction QA for review.
- Records source filename, page, table number and row number for each specification.
- Rejects duplicate PDF basenames in the ZIP before extraction, preventing nested-folder entries from silently overwriting one another.
- Reports unreadable/empty PDFs as QA errors and continues processing remaining PDFs; a damaged ZIP archive itself fails the run.
- May fail or misalign fields for scanned PDFs, rotated pages, multi-column or merged-cell tables, unexpected headers/column order, screenshots of tables, diagrams, footnotes or prose-only specifications.
- Does not interpret images or infer missing specs. An absent attribute means it was not listed in the extracted table; it does not mean zero or unsupported.
- Numeric values remain verbatim strings. Meaningful comparison requires attribute-specific parsing, unit conversion and validation.
- TOPS/TFLOPS figures may differ by precision, sparsity, operating mode and configuration. The catalog retains source labels/values and flags entries that need comparability review.
- Page-level provenance is included; bounding boxes, OCR confidence and character-level evidence are not currently captured.

## Review findings from this dataset

- **Aetina AIB-MN33-S1:** the first-page summary mentions 117 TOPS; the page-2 table distinguishes 70 TOPS standard from 117 TOPS Super mode. Both table values are retained and flagged for mode-aware interpretation.
- **Lifecycle:** Jetson TX2, Neousys NRU-120S and Seeed reComputer Industrial J2012 are marked EOL in their source tables. They remain in the catalog for completeness and are flagged for customer-facing review.
- **Missing information:** AI Blox MX1010-1 does not explicitly list a system memory capacity in its extracted specification table. The pipeline does not infer one from Jetson Nano compatibility.
- **Product levels:** module, developer kit and complete-system specifications should not be conflated. Source facts are preserved without assuming that a compatible module's specifications describe the full system.

## Where an LLM could help (outside ingestion)

A separate downstream assistant could propose canonical attribute mappings across vendor-specific labels, interpret prose-only specifications, identify possible contradictions, classify form factors and draft grounded product comparisons. It should retain the original text and page evidence, validate units and schema, mark uncertainty, and route ambiguous claims for human review. This does not change the deterministic, model-free ingestion boundary.

## Tests

```bash
pytest -q
```

The tests check the workbook sheet contract, 20-product/466-record counts, source/page provenance, all 466 source PDF table locations, known ambiguous performance values, lifecycle flags, strict table-header handling, incomplete rows, corrupt/empty PDFs, duplicate ZIP basenames, whitespace normalization, TOPS parsing and a fresh ZIP-to-workbook integration run. The integration test skips only when source PDFs are not present locally.

## Production improvements

Before production deployment, I would add a governed canonical attribute dictionary while retaining source labels; typed numeric value/unit/range fields; explicit product-form-factor and compatibility relationships; source snippets and bounding boxes; OCR/layout-specific extractors with regression fixtures; stronger semantic validation; and a human-review queue for ambiguous or conflicting claims.
