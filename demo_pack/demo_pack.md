# NVIDIA Marketplace — Rapidflare Pre-sales Demo Pack

**Audience:** Director of Applications Engineering and Sales team  
**Objective:** demonstrate how a source-grounded product-advisor workflow can help customers and Sales navigate a mixed NVIDIA/partner catalog.

## Catalog contents

The catalog was generated from the 20 supplied datasheets and contains 20 products and 466 specification records.

The workbook has five sheets:
- **Product Index:** one row per source PDF, with the extracted first-page product title and summary.
- **Specifications:** long-form attribute/value rows, retaining source category, source attribute, value, filename, page, table and row.
- **Run Summary:** processing counts and provenance coverage.
- **Review Flags:** lifecycle, performance-comparability and summary/table interpretation prompts.
- **Extraction QA:** structural warnings and errors detected by the parser.

Every specification row includes source filename and page. The 466 extracted rows were checked against their recorded source PDF table locations; no row-level mismatches were found. The source values are whitespace-normalized, not byte-for-byte reproductions of PDF formatting.

**Catalog:** `output/nvidia_product_catalog.xlsx`

**Ingestion:** deterministic Python/pdfplumber pipeline. No LLM, AI-model, external API or network calls occur during ingestion.

## Five prospect use cases

1. Customer self-service for direct specification questions.
2. Side-by-side comparisons that preserve units, precision and operating modes.
3. Requirement filtering across memory, power, thermal, I/O and lifecycle fields.
4. Initial shortlisting of complete industrial systems for a deployment scenario.
5. Sales enablement for recurring distributor questions, with source evidence and explicit unknowns.

## Demo questions and evidence

### 1. Specification lookup

**Customer:** "How much memory does Jetson AGX Orin 64GB have?"

**Answer:** 64 GB.

**Evidence:** `NVIDIA_Jetson_AGX_Orin_64GB_datasheet.pdf`, page 1.

### 2. Product comparison

**Customer:** "Compare Jetson Orin Nano 8GB and Jetson Orin NX 16GB using base-mode specifications only."

| Attribute | Jetson Orin Nano 8GB | Jetson Orin NX 16GB |
|---|---:|---:|
| Memory | 8 GB | 16 GB |
| Memory type | LPDDR5 | LPDDR5 |
| Memory bandwidth | 68 GB/s | 102 GB/s |
| Power envelope | 7–15 W | 10–25 W |
| Max AI performance (base) | 40 TOPS | 100 TOPS |
| Device type | System-on-Module | System-on-Module |

**Evidence:** `NVIDIA_Jetson_Orin_Nano_8GB_datasheet.pdf`, page 1; `NVIDIA_Jetson_Orin_NX_16GB_datasheet.pdf`, page 1.

**Caveat:** both documents also list Super-mode values. This comparison deliberately uses base values only. Confirm workload, power budget and operating mode before selecting.

### 3. Requirement filtering

**Customer:** "Which products explicitly list at least 16 GB of memory?"

Thirteen products meet the threshold:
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

Each value is in `Specifications` with its source filename and page.

**Caveat:** this is a memory-only filter, not a recommendation. It includes modules, developer kits and complete systems. AI Blox MX1010-1 is not included because its extracted specification table does not explicitly list system memory.

### 4. Industrial vision shortlist

**Customer:** "Recommend an initial candidate for a multi-camera industrial vision application."

**Initial candidate to investigate:** **Vecow EAC-2100**.

Its source lists four GMSL camera inputs; the first-page summary specifies four GMSL2 Fakra-Z inputs. It also lists four Ethernet ports, two PoE ports, fanless cooling, -20 to 65 °C operating range, 9–50 V input and Active lifecycle status. The 21 TOPS performance value is on page 2.

**Evidence:** `Vecow_EAC_2100_datasheet.pdf`, pages 1–2.

**Caveat / discovery questions:** This is a shortlist, not a final sizing decision. Confirm camera resolution/frame rate, camera interface, model and precision, throughput/latency targets, storage, site temperature, power and software requirements. A TOPS figure alone does not prove workload latency or throughput.

### 5. Unsupported question / abstention

**Customer:** "Which product has the lowest annual operating cost?"

**Answer:** The supplied datasheets do not contain annual operating cost or enough inputs to calculate it.

**Data needed:** purchase price, utilization, power draw under the target workload, electricity tariff, cooling overhead, maintenance and expected service life.

The advisor should say what the catalog cannot establish instead of inventing a ranking.

## Questions for the Sales representative

1. Is the intended buying motion a customer-facing assistant, an internal Sales copilot or both?
2. Which customer segment and top applications should the pilot prioritize?
3. Are these 20 datasheets the full launch catalog or a representative subset?
4. Which approved sources provide product revisions, lifecycle, pricing and availability?
5. Which recurring distributor questions consume the most applications-engineering time?
6. Which claims must the assistant avoid, such as performance guarantees or availability?
7. Which systems should a production deployment integrate with (PIM, ERP, CRM, website or document repository)?

## Assumptions and guardrails

- The supplied 20 PDFs are the source set for this exercise.
- Structured attributes come from the recognized specification tables; first-page summary prose is retained separately.
- Missing specifications are unknown, not zero and not inherited from a related SKU.
- Module, developer-kit and complete-system specifications are not interchangeable.
- Performance values must retain precision, sparsity and operating-mode qualifiers.
- Pricing, stock, warranty and annual operating cost are not assumed unless explicitly supported by a source.
- The prospect demo is a **simulated advisor conversation** grounded in the workbook, not a deployed customer-facing application.

## Production path

A production service could add document/layout classification, OCR fallback, deterministic extraction, LLM-assisted canonical mapping with evidence, unit-aware validation, human review, versioned catalogs, retrieval tools and usage analytics. High-risk numeric specifications, units, modes, compatibility and citations should remain subject to validation before publication.
