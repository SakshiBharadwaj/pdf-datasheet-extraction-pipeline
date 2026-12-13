# Loom recording scripts

These are recording scripts, not claims that a production agent has been deployed. For Loom 2, use a ChatGPT conversation with the workbook attached and the operating instructions in `agent_instructions.md` to simulate the product advisor.

## Loom 1 — Technical solution walkthrough (target: 5 minutes)

### 0:00–0:30 — Problem and scope
"I treated this as a product-data and retrieval problem. The input contains 20 NVIDIA and partner datasheets covering modules, developer kits and complete industrial systems. The objective is one searchable catalog with evidence for every extracted specification."

### 0:30–1:20 — Ingestion pipeline
"Here is the repository. The entry point is `src/ingest.py`. It accepts a ZIP, enumerates PDF files, extracts machine-readable tables with pdfplumber and writes one Excel workbook. Ingestion makes no LLM, AI-model, external API or network calls. It recognizes the supplied three-column specification header and does not treat arbitrary tables as specifications."

"Whitespace is normalized, but the source attribute and value wording are retained. Every specification row carries the source filename, PDF page, table number and row number. Duplicate PDF basenames are rejected to prevent overwrites. Unreadable PDFs and incomplete rows are surfaced as QA issues."

### 1:20–2:20 — Workbook design
"Open the workbook. It has five sheets: Product Index, Specifications, Run Summary, Review Flags and Extraction QA. Product Index has one record per PDF. Specifications is long-form: one row per attribute/value, rather than forcing every product into the same wide schema. This is important because a developer kit, module and finished system do not share identical attributes."

"The latest source audit processed 20 PDFs and 466 specification rows. All 466 rows matched their original PDF table cells at the recorded page/table/row location. The product titles and first-page summaries also matched the extracted PDF text after whitespace normalization."

### 2:20–3:20 — Data integrity examples
"Here are examples of why provenance and review matter. Aetina's table distinguishes 70 TOPS standard from 117 TOPS Super mode. AI Blox lists Jetson Nano compatibility and onboard storage, but does not explicitly state system memory, so the catalog does not infer it. TX2, Neousys NRU-120S and Seeed J2012 are retained but flagged as EOL."

"Performance values are preserved with their source labels and units. They are not treated as directly comparable if precision, sparsity or operating mode differs."

### 3:20–4:15 — Tests and CI
"Tests cover the workbook contract, provenance, known edge cases, the full ZIP-to-workbook rebuild, unexpected table headers, incomplete rows, corrupt or empty PDFs, duplicate filenames, whitespace normalization and TOPS parsing. GitHub Actions packages the 20 PDFs, rebuilds the workbook and runs the tests on every push."

Show the latest successful Actions run:
https://github.com/SakshiBharadwaj/pdf-datasheet-extraction-pipeline/actions/runs/49114797657

### 4:15–5:00 — Limitations and next steps
"This is a deterministic extractor for the supplied layout, not a universal PDF understanding system. Scanned documents, rotated pages, merged cells, new table headers, diagrams and prose-only specifications may require OCR or layout-specific extraction. Production improvements would add document classification, OCR fallback, canonical attribute mapping, unit-aware validation, source snippets or bounding boxes, versioning and a human-review workflow. An LLM could propose mappings or summarize evidence downstream, but should not silently overwrite engineering values."

## Loom 2 — Simulated prospect demo (target: 5 minutes)

**Before recording:** Open a fresh ChatGPT conversation, attach `output/nvidia_product_catalog.xlsx`, paste the operating rules from `agent_instructions.md`, and keep the workbook visible in the conversation. This is a simulated advisor experience using the supplied catalog; do not describe it as a deployed application.

### 0:00–0:25 — Opening
"Imagine a customer knows their application requirements but does not know which datasheet or product family to start with. This product-advisor workflow uses the supplied catalog to answer questions and show the evidence behind each answer."

### 0:25–1:00 — Direct specification lookup
Ask: **"How much memory does Jetson AGX Orin 64GB have? Give me the source."**

Expected answer: **64 GB**. Evidence: `NVIDIA_Jetson_AGX_Orin_64GB_datasheet.pdf`, page 1.

### 1:00–2:00 — Compare products carefully
Ask: **"Compare Jetson Orin Nano 8GB and Jetson Orin NX 16GB using base-mode specifications only."**

Expected comparison:
- Memory: 8 GB vs 16 GB.
- Memory type: LPDDR5 for both.
- Memory bandwidth: 68 GB/s vs 102 GB/s.
- Power envelope: 7–15 W vs 10–25 W.
- Max AI performance, base: 40 TOPS vs 100 TOPS.
- Device type: System-on-Module for both.

Evidence: `NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, page 1; `NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf`, page 1.

Say explicitly: "The datasheets also list Super-mode values. I am keeping those separate rather than mixing modes in one comparison."

### 2:00–2:45 — Requirement filtering
Ask: **"Which catalog products explicitly list at least 16 GB of memory?"**

Expected result: 13 products:
- IGX Orin 700 — 64 GB
- IGX T5000 — 128 GB
- IGX Thor Developer Kit Mini — 128 GB
- Jetson AGX Orin 32GB — 32 GB
- Jetson AGX Orin 64GB — 64 GB
- Jetson AGX Orin Industrial — 64 GB
- Jetson AGX Thor T5000 — 128 GB
- Jetson AGX Xavier 32GB — 32 GB
- Jetson Orin NX 16GB — 16 GB
- Jetson T4000 — 64 GB
- Jetson Xavier NX 16GB — 16 GB
- Neousys NRU-120S — 32 GB
- Seeed reComputer Industrial J2012 — 16 GB

Explain that this is a memory filter, not a recommendation: the results include modules, kits and complete systems. AI Blox MX1010-1 is not included because its system memory capacity is not explicitly listed.

### 2:45–3:45 — Industrial use case
Ask: **"I need an edge platform for a multi-camera industrial vision system. What is an initial candidate and what should I validate?"**

Expected shortlist candidate: **Vecow EAC-2100**. Its datasheet lists four GMSL camera inputs; the first-page summary specifies GMSL2 Fakra-Z, four Ethernet ports, two PoE ports, fanless cooling, a -20 to 65 °C operating range and 9–50 V input. The 21 TOPS performance value is on page 2. Lifecycle status is Active.

Evidence: `Vecow_EAC_2100_datasheet.pdf`, pages 1–2.

Then say: "This is a candidate for further evaluation, not a performance guarantee. I would confirm camera resolution and frame rate, model/precision, throughput and latency targets, storage, site temperature, power and software requirements."

### 3:45–4:25 — Unsupported question and abstention
Ask: **"Which product has the lowest annual operating cost?"**

Expected answer: the supplied datasheets do not provide annual operating cost or enough information to calculate it. The advisor should request purchase price, utilization, workload power draw, electricity tariff, cooling overhead, maintenance and service-life assumptions.

### 4:25–5:00 — Close
"The value is faster first-line product discovery, consistent answers and source traceability. The pilot covers these 20 documents. A production deployment would connect approved product revisions, pricing and availability sources and introduce governance and human review."

## Recording checklist
- Keep each recording close to five minutes.
- Show the repository and actual workbook in Loom 1.
- Show the workbook attached to the simulated advisor conversation in Loom 2.
- Keep the source filenames and page references visible when demonstrating answers.
- Do not claim the simulated ChatGPT conversation is a deployed Rapidflare application.
- Add both Loom URLs to the assignment submission README or email after recording.
