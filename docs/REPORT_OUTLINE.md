# CirculAI (SDG 12) — Documentation Report Workspace

> **Buddy Track B Workspace:** Organized to match the exact **11 mandatory sections** in `[DS314] Final Project Instructions.pdf` (Deadline: **December 19, 2026**). Fill each section as its matching Day 1–7 engineering milestone finishes.

---

## 1. Project Overview *(Day 1 — Buddy)*
- **Chatbot Name:** CirculAI
- **Selected SDG:** UN SDG 12 — Responsible Consumption and Production (Targets 12.2, 12.3, 12.5, 12.6)
- **Target Users:** Philippine SMEs/cafes and university campus operations (canteens, labs, student facilities).
- **Problem / Need:** <!-- TODO: Explain why generic SDG trivia doesn't help SMEs/campuses quantify waste or navigate RA 9003 / RA 11898. -->
- **What CirculAI Can Do:** <!-- TODO -->
- **What CirculAI Cannot Do (Scope Limits):** <!-- TODO: Not a replacement for DENR-accredited ECAR third-party EPR audits or official LGU fee schedules absent from knowledge/. -->

## 2. Chatbot Design and Branding *(Day 6 — Buddy)*
- **Identity, Personality & Tone:** <!-- TODO -->
- **UI Screenshots & Design Choices:** <!-- TODO: Insert screenshots from web/ once branded. -->

## 3. System Architecture and Workflow *(Day 4 — Buddy)*
- **Architecture Diagram (Mermaid / Image):** <!-- TODO: Diagram User -> web/ -> main.py -> memory.py -> LangGraph decide/tool -> Response. -->
- **Message Processing Flow:** <!-- TODO -->

## 4. Knowledge Base and RAG *(Day 1–2 — Buddy)*
| Source File | Collection | Pages / Format | Origin | Real vs. Synthetic | Cleaning / Prep Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `knowledge/un_sdg/un_sdg12_extended_report_2026.pdf` | `un_sdg` | 16 pages (PDF) | UN Statistics Division (`unstats.un.org`) | Real | Direct official UN PDF (`pypdf` verified) |
| `knowledge/un_sdg/un_metadata_12_3_1b_food_waste.pdf` | `un_sdg` | 8 pages (PDF) | UNSD Indicator Metadata | Real | Direct official UN PDF (`pypdf` verified) |
| `knowledge/un_sdg/un_metadata_12_5_1_recycling.pdf` | `un_sdg` | 7 pages (PDF) | UNSD Indicator Metadata | Real | Direct official UN PDF (`pypdf` verified) |
| `knowledge/un_sdg/un_metadata_12_6_1_sustainability_reporting.pdf` | `un_sdg` | 9 pages (PDF) | UNSD Indicator Metadata | Real | Direct official UN PDF (`pypdf` verified) |
| `knowledge/un_sdg/un_sdg12_targets.md` | `un_sdg` | Markdown | UN DESA (`sdgs.un.org/goals/goal12`) | Real | HTML stripped to clean Markdown |
| `knowledge/circular_framework/emf_circular_economy_overview.md` | `circular_framework` | Markdown | Ellen MacArthur Foundation | Real | HTML stripped to clean Markdown |
| `knowledge/ph_policy/ra_9003_ecological_solid_waste_management_act_2000.pdf` | `ph_policy` | 44 pages (PDF) | FAOLEX / Official PH Act | Real | Direct official PDF (`pypdf` verified) |
| `knowledge/ph_policy/denr_dao_2023_02_ra_11898_epr_irr.pdf` | `ph_policy` | 44 pages (PDF) | FAOLEX / DENR DAO 2023-02 (IRR of RA 11898) | Real | Direct official PDF (`pypdf` verified) |
| `knowledge/ph_policy/ra_9003_ecological_solid_waste_management_act.md` | `ph_policy` | Markdown | Lawphil (`ra_9003_2001.html`) | Real | CP1252 decoded & cleaned |
| `knowledge/ph_policy/ra_11898_epr_act_2022.md` | `ph_policy` | Markdown | Lawphil (`ra_11898_2022.html`) | Real | CP1252 decoded & cleaned |

- **Retrieval Mechanism & Limitations:** <!-- TODO (Day 2) -->

## 5. Tool Calling and Agentic Behavior *(Day 3 — Buddy)*
*(Document at least 3 functional tools: `search_sdg_policy`, `calculate_waste_impact`, `score_circularity_readiness`, `recommend_5r_interventions`)*
- **Action Selection Logic (`decide` vs. `tool`):** <!-- TODO -->
- **Sample Interactions per Tool:** <!-- TODO -->

## 6. Memory *(Day 5 — Buddy)*
- **What Is Remembered & Retention Window:** `HISTORY_MESSAGES = 10` sliding window per browser session (`agent/memory.py`).
- **Multi-Turn Memory Example (Turn 1 Audit → Turn 2 Recalculation):** <!-- TODO -->

## 7. System Prompt and Guardrails *(Day 4 — Buddy)*
- **Core Instructions (`agent/prompt.py`):** <!-- TODO -->
- **Out-of-Scope, Missing Evidence & Prompt-Injection Guardrails:** <!-- TODO -->

## 8. Customizations and Contributions *(Day 5–7 — Buddy)*
- **Starter Provided (`ds314-chatbot-starter`):** FastAPI scaffold, cookie session memory, LangGraph `decide → tool` skeleton, `Tool` dataclass.
- **Team Customizations Added:** <!-- TODO -->
- **Rogelio Q. Mandamian III (Track A — Architecture & Core Engine):** <!-- TODO -->
- **Buddy Contribution (Track B — Corpus, QA Scenarios, Branding & Report):** <!-- TODO -->

## 9. Testing and Results *(Day 6 — Buddy)*
| Test # | Required Scenario (PDF Rubric) | Input | Expected Behavior | Actual Result |
| :-: | :--- | :--- | :--- | :--- |
| **1** | Retrieval from knowledge base | <!-- TODO --> | <!-- TODO --> | <!-- TODO --> |
| **2** | Each of the 3+ tools used | <!-- TODO --> | <!-- TODO --> | <!-- TODO --> |
| **3** | Memory across multiple messages | <!-- TODO --> | <!-- TODO --> | <!-- TODO --> |
| **4** | Choosing an appropriate action | <!-- TODO --> | <!-- TODO --> | <!-- TODO --> |
| **5** | Out-of-scope / prompt override attempt | <!-- TODO --> | <!-- TODO --> | <!-- TODO --> |
| **6** | Missing info or tool failure | <!-- TODO --> | <!-- TODO --> | <!-- TODO --> |

## 10. Limitations and Recommendations *(Day 7 — Buddy)*
- <!-- TODO -->

## 11. References *(Day 7 — Buddy)*
- <!-- TODO: UN SDGs, Ellen MacArthur Foundation, RA 9003, RA 11898, FastAPI, LangGraph, Gemini API, etc. -->
