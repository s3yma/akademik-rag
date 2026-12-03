*[Türkçe sürüm için tıklayın (Turkish version)](README.tr.md)*

# Agentic RAG for Academic Regulations and Scholarship Guidelines

This project is an Agentic RAG (Retrieval-Augmented Generation) prototype designed to reduce **cross-document contamination** and **hallucination** when querying structured, structurally similar regulatory documents—specifically official TÜBİTAK (Scientific and Technological Research Council of Türkiye) scholarship call announcements.

The repository implements and benchmarks a standard (Baseline) RAG pipeline against an Agentic RAG architecture equipped with a Hybrid Router and an Auditor Agent on the same evaluation set.

---

## Problem Statement

When multiple official documents with overlapping terminology (e.g., `2210-A`, `2210-C`, `2210-D`, `2211-E` scholarship guidelines) are indexed in a single vector store, standard semantic similarity search frequently retrieves high-scoring chunks from unrelated programs. This leads to:
1. Confusing eligibility rules across different scholarship programs.
2. Misinterpreting restrictions or termination clauses out of context.

---

## System Architecture

The project consists of two main pipelines:

### 1. Data Ingestion & Indexing (`ingest.py`)
* **Document Loading:** Loads 107 pages of official Turkish PDF guidelines from `docs/`, preserving source filename and page number metadata.
* **Structure-Aware Chunking:** Splits documents into 266 chunks (`chunk_size=1000`, `chunk_overlap=200`) using custom separators (`\nMADDE `, `\nMadde `) to preserve regulatory article boundaries.
* **Batched Embedding & Persistence:** Generates embeddings using `models/gemini-embedding-001` in rate-limited batches of 50 chunks and persists them locally via `Chroma`.

### 2. Querying & Auditing Pipeline (`rag_agent.py`)
While the baseline (`rag_baseline.py`) retrieves the top `k=4` chunks directly, the Agentic pipeline operates in three stages:
1. **Hybrid Router (Regex + LLM):** First scans the query via Regex for explicit program codes (`2210-C`, `2211-E`, etc.). If none are found, an LLM-based router maps implicit phrases (e.g., *"priority areas"*, *"industry-oriented"*) to the corresponding program codes. A wider candidate pool (`k=16`) is retrieved and filtered by source metadata down to the top `k=4` relevant chunks.
2. **Citation-Enforced Generator:** Uses `gemini-3.5-flash-lite` to generate answers strictly grounded in the filtered context, requiring inline `[Filename, Page X]` citations.
3. **Auditor Agent:** Evaluates the generated answer against the retrieved context across three criteria: *Faithfulness*, *Program-Source Alignment*, and *Restriction Distortion*, outputting either `APPROVED` (`ONAYLANDI`) or `RISKY` (`RİSKLİ`).

---

## Evaluation & Results (`eval.py`)

Both architectures were evaluated on a 10-question benchmark covering explicit rule queries, implicit (code-free) queries, cross-program comparisons, and out-of-context hallucination traps:

| Q# | Category | Routed Code(s) | Baseline Precision | Agentic Precision | Baseline Audit | Agentic Audit |
|---|---|---|---|---|---|---|
| 1 | Explicit Rule | 2210-C | 100% | 100% | RISKY | APPROVED |
| 2 | Explicit Rule | 2210-A | 25% | 100% | APPROVED | RISKY |
| 3 | Explicit Rule | 2210-D | 100% | 100% | APPROVED | APPROVED |
| 4 | Explicit Rule | 2211-E | 50% | 100% | RISKY | APPROVED |
| 5 | Implicit (No Code) | 2210-C | 75% | 100% | RISKY | APPROVED |
| 6 | Implicit (No Code) | 2210-D | 100% | 100% | APPROVED | APPROVED |
| 7 | Implicit (No Code) | 2211-E | 75% | 100% | APPROVED | RISKY |
| 8 | Cross-Comparison | 2210-A, 2210-C | 100% | 100% | APPROVED | APPROVED |
| 9 | Cross-Comparison | 2210-C, 2211-E | 75% | 100% | APPROVED | RISKY |
| 10 | Hallucination Trap | 2210-C | 100% | 100% | APPROVED | APPROVED |

### Summary Metrics
* **Average Retrieval Precision:** Baseline `80.0%` → Agentic `100.0%`
* **Auditor Approval Rate:** Baseline `7/10` → Agentic `7/10`

---

## Limitations & Future Work

While the Hybrid Router eliminated cross-document contamination on the test set, the evaluation highlights several architectural limitations:

* **Self-Evaluation Bias & Judge Variance:** Both generation and auditing rely on the same lightweight model (`gemini-3.5-flash-lite`). The baseline passing the audit on Q2 despite 25% retrieval precision indicates variance when a lightweight model evaluates multi-criteria constraints.
* **Unbalanced Context in Comparisons:** For multi-program comparison queries (e.g., Q9), retrieving a fixed `k=4` total chunks can cause one program to dominate the context window, leaving the other underrepresented.
* **Sample Size:** The 10-question benchmark serves as a diagnostic prototype rather than a statistically generalizable evaluation.