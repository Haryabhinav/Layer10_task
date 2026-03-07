# Layer10 Memory System

A **grounded long-term memory system** that converts unstructured organizational data into queryable knowledge graphs with evidence-backed facts.

---

## Documentation

| File | Purpose | Audience |
|------|---------|----------|
| **[SYSTEM_DESIGN.md](SYSTEM_DESIGN.md)** | How the system works - detailed explanation | Users, Evaluators |
| **[REPRODUCIBILITY_GUIDE.md](REPRODUCIBILITY_GUIDE.md)** | Complete setup and run guide | Users, Evaluators |
| **[outputs/README.md](outputs/README.md)** | Output formats and usage | Users, Developers |

---

## System Architecture


### High-Level Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         EXTERNAL SOURCES                             │
│  GitHub Issues │ Emails │ Slack │ Jira │ Documents │ Conversations   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      INGESTION → EXTRACTION                          │
│  • Artifact deduplication (content hash)                            │
│  • LLM-based extraction (Gemini 2.5 Flash)                          │
│  • Evidence enforcement (no claim without proof)                   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   BITEMPORAL DATABASE LAYER                          │
│  • Entities, Claims, Evidence (with timestamps)                    │
│  • Immutable ledger (never UPDATE/DELETE, only INSERT)             │
│  • Merge ledger (reversible entity canonicalization)               │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       RETRIEVAL → API → UI                           │
│  • Query engine (current + historical)                             │
│  • REST API (FastAPI)                                              │
│  • Graph visualization (Next.js + Cytoscape.js)                    │
└─────────────────────────────────────────────────────────────────────┘
```

### Key Components

| Component | Technology | Description |
|-----------|-----------|-------------|
| **Database** | PostgreSQL 15+ | Bitemporal storage with ACID guarantees |
| **Backend** | Python, FastAPI, SQLAlchemy 2.0 | Async API and extraction pipeline |
| **LLM** | Google Gemini 2.5 Flash | Structured knowledge extraction |
| **Frontend** | Next.js 14, Cytoscape.js | Interactive graph visualization |

### Data Flow

```
Artifact (source)
    ↓ Evidence (exact quote)
    ↓ Claim (fact about entity)
    ↓ Entity (person/component/concept)
    ↓ Canonical Entity (after deduplication)
```

---

## Key Features

- **Evidence-First Extraction** - Every claim requires supporting source quotes
- **Bitemporal Tracking** - Validity time (when true) + System time (when learned)
- **Immutable Ledger** - Never update/delete core knowledge, only append
- **Reversible Merges** - Entity canonicalization with full undo capability
- **Historical Queries** - Query memory as of any point in time
- **Conflict Detection** - Identify and track contradictory facts
- **Interactive Visualization** - Explore knowledge graph in web UI

---

## Quick Start

### Prerequisites
- Docker and Docker Compose
- Python 3.9+
- Node.js 18+
- Google Gemini API key ([get one free](https://aistudio.google.com/app/apikey))

### Installation

```bash
# 1. Install dependencies
pip install -r requirements.txt
cd frontend && npm install && cd ..

# 2. Configure environment
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY

# 3. Start database
docker-compose up -d postgres

# 4. Ingest sample data (optional)
python scripts/convert_github_to_corpus.py
python scripts/ingest_corpus.py --file data/corpus/kubernetes_corpus.json

# 5. Run extraction pipeline
python scripts/run_extraction.py

# 6. Start services
# Terminal 1: Backend
uvicorn backend.api.main:app --reload

# Terminal 2: Frontend
cd frontend && npm run dev
```

### Access the System
- **Visualization UI:** http://localhost:3000
- **API Documentation:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

---

## Project Structure

```
layer10_task/
├── backend/                    # Python FastAPI backend
│   ├── api/                    # REST API endpoints
│   │   └── main.py             # All endpoints with OpenAPI docs
│   ├── core/                   # Database and models
│   │   ├── database.py         # Connection and async session
│   │   ├── models.py           # SQLAlchemy models
│   │   ├── config.py           # Configuration management
│   │   └── observability.py    # Structured logging
│   ├── extraction/             # LLM extraction pipeline
│   │   └── pipeline.py         # Gemini 2.5 Flash extraction
│   ├── graph/                  # Deduplication
│   │   └── deduplicator.py     # Entity/claim/artifact dedup
│   ├── retrieval/              # Query engine
│   │   └── engine.py           # Memory graph queries
│   └── verification/           # Integrity checks
│       └── integrity.py        # 6 automated sanity checks
├── frontend/                   # Next.js visualization UI
│   └── src/
│       ├── app/                # Next.js App Router
│       │   ├── page.tsx        # Main layout
│       │   └── layout.tsx      # Root layout
│       ├── components/         # React components
│       │   ├── Header.tsx      # Search and filter
│       │   ├── GraphView.tsx   # Cytoscape graph
│       │   ├── Sidebar.tsx     # Inspector panel
│       │   ├── EntityCard.tsx  # Entity display
│       │   ├── ClaimCard.tsx   # Claim display
│       │   └── EvidencePanel.tsx # Evidence viewer
│       ├── lib/
│       │   └── api.ts          # API client (TypeScript)
│       └── types/
│           └── index.ts        # TypeScript interfaces
├── migrations/                 # Database schema
│   └── 001_initial_schema.up.sql  # Complete schema (all tables)
├── scripts/                    # Utility scripts
│   ├── ingest_github.py        # Fetch from GitHub API
│   ├── convert_github_to_corpus.py  # Convert to artifact format
│   ├── ingest_corpus.py        # Ingest artifacts into DB
│   └── run_extraction.py       # Run LLM extraction
├── tests/                      # Test suite
│   ├── unit/                   # Unit tests
│   └── integration/            # Integration tests
├── outputs/                    # Generated outputs and exports
│   ├── memory_store.json       # Serialized knowledge graph
│   ├── example_context_packs.json  # Example query results
│   └── README.md               # Outputs documentation
├── data/corpus/                # Corpus data files
├── docker-compose.yml          # Docker services
├── requirements.txt            # Python dependencies
├── SYSTEM_DESIGN.md            # System design and how it works
├── REPRODUCIBILITY_GUIDE.md    # Detailed setup guide
└── README.md                   # This file
```

---

## Core Concepts

### Bitemporal Data Model

Every fact is tracked with **two time dimensions**:

| Dimension | Question | Example |
|-----------|----------|---------|
| **Validity Time** | When was this true? | "PSP deprecated June 13, 2024" |
| **System Time** | When did we know it? | "We learned this Sept 1, 2024" |

**Why both?** To answer "What did we believe when we made decision X?"

### Evidence Grounding

```
Claim: "PodSecurityPolicy is deprecated"
  ├─ Evidence Quote: "PSP will be removed in v1.25"
  ├─ Source: kubernetes-issue-12345
  ├─ Author: thockin
  └─ Confidence: 95%
```

Every claim **must** have at least one evidence quote linking to source material.

### Immutable Ledger

We **never UPDATE or DELETE** core knowledge. We only INSERT new records.

**Benefits:**
- Complete audit trail
- Reversible operations
- Historical queries
- Debugging-friendly

---

## Outputs

The `outputs/` directory contains:
- **`memory_store.json`** - Serialized memory graph (entities, claims, evidence)
- **`example_context_packs.json`** - Example retrieval results for sample queries

**See [outputs/README.md](outputs/README.md)** for detailed documentation of output formats and data structure.

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/ready` | Database readiness |
| POST | `/api/v1/ingest` | Ingest new artifact |
| POST | `/api/v1/query` | Query memory graph |
| GET | `/api/v1/entities/{id}` | Get entity details |
| POST | `/api/v1/merges` | Merge entities |
| POST | `/api/v1/merges/{id}/undo` | Undo merge |
| GET | `/api/v1/integrity` | System integrity check |

### Query Example

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query": "PodSecurityPolicy"}'
```

**Response:**
```json
{
  "entities": [...],
  "claims": [...],
  "evidence": [...],
  "conflicts": [],
  "provenance": ["kubernetes-issue-12345"]
}
```

---

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=backend --cov-report=html

# Run specific test suite
pytest tests/unit/ -v
pytest tests/integration/ -v
```

---

## Database Schema

Single comprehensive schema file: `migrations/001_initial_schema.up.sql`

**Key Tables:**
- `artifacts` - Immutable source documents
- `entities` - People, components, concepts (bitemporal)
- `claims` - Facts about entities (bitemporal)
- `evidence` - Quotes linking claims to artifacts
- `entity_merges_ledger` - Reversible entity canonicalization
- `claim_disputes` - Conflict tracking
- `system_events` - Audit log

**Apply schema:**
```bash
docker-compose up -d postgres
# Schema auto-applied on first start
```

---

## Support & Documentation

| Need | Reference |
|------|-----------|
| **Complete setup guide** | [REPRODUCIBILITY_GUIDE.md](REPRODUCIBILITY_GUIDE.md) |
| **How the system works** | [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) |
| **Output formats** | [outputs/README.md](outputs/README.md) |
| **API documentation** | http://localhost:8000/docs (once running) |

---

## Implementation Status

| Component | Status |
|-----------|--------|
| Database Schema | ✅ Complete |
| Artifact Storage | ✅ Content hash deduplication |
| Extraction Pipeline | ✅ Gemini 2.5 Flash |
| Entity & Claim Schema | ✅ Bitemporal tracking |
| Evidence Grounding | ✅ Every claim has evidence |
| Deduplication | ✅ 3 levels (artifact/claim/entity) |
| Memory Graph | ✅ Recursive merge resolution |
| Retrieval API | ✅ Current + historical queries |
| Visualization UI | ✅ Next.js + Cytoscape |
| Merges & Duplicates | ✅ Reversible operations |
| Claim History & Conflicts | ✅ Full tracking |
| Idempotent Ingestion | ✅ Content hash prevents dupes |

---

**Built for Layer10** - Grounded Long-Term Memory for Organizational Knowledge
