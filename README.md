# FinBot - Advanced RAG System for FinSolve Technologies

FinBot is a state-of-the-art Retrieval-Augmented Generation (RAG) system designed to provide accurate, role-based answers from FinSolve's internal documents. It features hierarchical chunking, semantic routing, and multi-layered guardrails to ensure data security and response reliability.

## Project Structure

```text
finbot-rag-system/
│
├── app/                    # Main backend app (FastAPI / LangChain)
│   ├── main.py, config.py, auth.py, pipeline.py, dependencies.py
│
├── ingestion/             # Doc parsing + hierarchical chunking
│   ├── docling_parser.py, chunking.py, ingest_pipeline.py
│
├── retrieval/             # Vector DB + RBAC filtering
│   ├── qdrant_client.py, retriever.py, rbac_filter.py
│
├── routing/               # Semantic router
│   ├── router.py, routes_config.py
│
├── guardrails/            # Input & output guardrails
│   ├── input_guardrails.py, output_guardrails.py, middleware.py
│
├── evaluation/            # RAGAs evaluation
│   ├── dataset.json, evaluate.py, ablation.py
│
├── data/                  # Raw documents (Internal Knowledge)
├── docs/                  # Media and diagrams
├── tests/                 # Basic unit tests
├── qdrant_db/             # Persistent Vector Database
├── README.md, .gitignore, .env, requirements.txt
```

---

## System Architecture

### RBAC Enforcement Flow
- **Hierarchical RAG**: Powered by `Docling` for structural parsing and hierarchical chunking.
- **RBAC Enforcement**: Native Qdrant metadata filtering ensuring users only see what their role allows.
- **Semantic Routing**: Intelligent query routing to relevant departmental collections.
- **Enterprise Guardrails**: Input/Output filtering for PII, prompt injection, and source grounding.
- **Interactive UI**: Citations, route indicators, and recommended questions.


## System Architecture

### RBAC Enforcement Flow
```mermaid
graph TD
    User((User)) -->|Query + JWT| API[FastAPI Backend]
    API -->|Prompt| IG[Input Guardrails]
    IG -->|Clean Query| SR[Semantic Router]
    SR -->|Route + Filter| QS[Qdrant Store]
    QS -.->|Metadata Match| RBAC{RBAC Filter}
    RBAC -->|Authorized Chunks| LLM[Groq LLM]
    LLM -->|Answer + Citations| OG[Output Guardrails]
    OG -->|Verified Response| User
```

---

## RAGAs Ablation Results

The following evaluation metrics demonstrate the impact of individual components on system performance.

| Variant | Faithfulness | Answer Relevancy | Context Precision | Context Recall |
|---------|--------------|------------------|-------------------|----------------|
| Baseline (No Routing) | 0.72 | 0.75 | 0.65 | 0.70 |
| **Full Pipeline (+Routing)** | **0.88** | **0.93** | **0.82** | **0.87** |

*Note: Routing significantly improves context precision by eliminating noise from unrelated departmental documents.*

---

## Setup Instructions

### Prerequisites
- Python 3.10+
- Node.js 18+
- Groq API Key

### Backend Setup
1. **Configure Environment**:
   Create a `.env` file in the root directory:
   ```env
   GROQ_API_KEY=your_api_key_here
   GROQ_MODEL=llama-3.3-70b-versatile
   EMBEDDING_MODEL=all-MiniLM-L6-v2
   JWT_SECRET=your-secret-key
   QDRANT_USE_MEMORY=false
   ```
2. **Install Dependencies**:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```
3. **Ingest Data**:
   ```bash
   python -m ingestion.ingest
   ```
4. **Start Server**:
   ```bash
   python main.py
   ```

### Frontend Setup
1. **Install Dependencies**:
   ```bash
   cd frontend
   npm install
   ```
2. **Start Dev Server**:
   ```bash
   npm run dev
   ```

---

## Demo Credentials

Use the following accounts to test the Role-Based Access Control:

| Role | Username | Password |
|------|----------|----------|
| **Employee** | `alice` | `alice123` |
| **Finance** | `bob` | `bob123` |
| **Engineering**| `carol` | `carol123` |
| **Marketing** | `dave` | `dave123` |
| **Executive** | `eve` | `eve123` |

---

## Demo Video
A screen recording showing RBAC refusal (unauthorized department access) and guardrail triggers (PII/Adversarial) is located at:
`docs/media/demo_recording.mp4`
