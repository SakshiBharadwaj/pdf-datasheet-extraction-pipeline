# Prospect demo guide

## Scenario
A prospect is evaluating edge AI platforms for an industrial deployment. They need to shortlist hardware while considering performance, memory, I/O, operating conditions and lifecycle status.

## Suggested flow
1. Start with the Product Index to explain the breadth of the catalog.
2. Filter Specifications by product and attribute to inspect the original value.
3. Open the source PDF and page recorded on the same row to verify a claim.
4. Use Review Flags to identify EOL products and performance figures that require mode/basis checks.
5. Explain that missing information remains missing rather than being inferred from a related Jetson module.
6. Close by explaining the current parser's supported table format and how a reviewed OCR/layout-specific extractor could extend coverage.

## Guardrails for the demo
- Do not compare TOPS values until precision, sparsity, operating mode and configuration are understood.
- Do not recommend EOL products for a new deployment without clearly disclosing lifecycle status.
- Do not infer memory or other missing attributes.
- Every factual answer should point to the source datasheet and page.
- The ingestion process is deterministic and does not call an LLM.
