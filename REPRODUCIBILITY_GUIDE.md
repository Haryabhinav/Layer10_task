# Layer10 Memory System - Reproducibility Guide

This guide provides complete instructions to reproduce and evaluate the Layer10 Memory System from scratch.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Environment Setup](#2-environment-setup)
3. [Starting the System](#3-starting-the-system)
4. [Ingesting Data](#4-ingesting-data)
5. [Running Extraction](#5-running-extraction)
6. [Testing & Verification](#6-testing--verification)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Prerequisites

### Required Software

| Software | Version | Purpose |
|----------|---------|---------|
| **Docker Desktop** | Latest | Run PostgreSQL database |
| **Python** | 3.9+ | Backend API and extraction |
| **Node.js** | 18+ | Frontend visualization |
| **Git** | Latest | Clone repository |

### Required API Keys

| Service | Purpose | How to Get |
|---------|---------|------------|
| **Google Gemini** | LLM extraction | [Get free API key](https://aistudio.google.com/app/apikey) |
| **GitHub Token** (optional) | Fetch more data | Generate at github.com/settings/tokens |

### Verify Installation

```bash
docker --version    # Should show Docker version
python --version    # Should be 3.9+
node --version      # Should be 18+
npm --version       # Should be 9+
```

---

## 2. Environment Setup

### Step 2.1: Clone and Navigate

```bash
cd layer10_task
```

### Step 2.2: Configure Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env file and add your Gemini API key
# Required variables:
#   GEMINI_API_KEY=your_key_here
#   DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/layer10
```

### Step 2.3: Install Python Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

**Expected:** Packages install successfully including FastAPI, SQLAlchemy, asyncpg, etc.

### Step 2.4: Install Frontend Dependencies

```bash
cd frontend
npm install
cd ..
```

**Expected:** `node_modules/` directory created with all packages installed.

---

## 3. Starting the System

### Step 3.1: Start Database

```bash
docker-compose up -d postgres
```

**Verify:**
```bash
docker-compose ps
```

Expected: `postgres` container status is `Up`.

**Verify Schema:**
```bash
docker-compose exec postgres psql -U postgres -d layer10 -c "\dt"
```

Expected tables: `artifacts`, `entities`, `claims`, `evidence`, `entity_merges_ledger`, `claim_disputes`, `entity_aliases`, `extraction_runs`, `system_events`

### Step 3.2: Start Backend API

**Open Terminal 1:**

```bash
# Make sure virtual environment is activated
uvicorn backend.api.main:app --reload --host 0.0.0.0 --port 8000
```

**Verify:**
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{"status": "healthy", "timestamp": "...", "version": "1.0.0"}
```

### Step 3.3: Start Frontend (Optional, for visualization)

**Open Terminal 2:**

```bash
cd frontend
npm run dev
```

**Access:** http://localhost:3000

---

## 4. Ingesting Data

### Step 4.1: Use Sample Data (Included)

The repository includes sample Kubernetes issues in `data/corpus/`.

Check if data exists:
```bash
# Windows
dir data\corpus\kubernetes_corpus.json

# Mac/Linux
ls -lh data/corpus/kubernetes_corpus.json
```

If missing, proceed to Step 4.2.

### Step 4.2: Fetch Fresh Data (Optional)

```bash
# Fetch 100 real issues from kubernetes/kubernetes
python scripts/ingest_github.py
```

Expected output:
```
Fetching issues from kubernetes/kubernetes...
Fetched 100 issues with 1341 comments
Saved to: data/corpus/kubernetes_issues.json
```

### Step 4.3: Convert to Corpus Format

```bash
python scripts/convert_github_to_corpus.py
```

Expected output:
```
Reading data/corpus/kubernetes_issues.json...
Converting 100 issues to artifact format...
Conversion complete!
  Input:  100 issues
  Output: 100 artifacts
  Saved to: data/corpus/kubernetes_corpus.json
```

### Step 4.4: Ingest into Database

**Open Terminal 3 (with virtual environment activated):**

```bash
python scripts/ingest_corpus.py --file data/corpus/kubernetes_corpus.json
```

Expected output:
```
======================================================================
LAYER10 CORPUS INGESTION
======================================================================
Reading corpus file: data/corpus/kubernetes_corpus.json
Found 100 artifacts to ingest
Source: github.com/kubernetes/kubernetes

[1/100] ✓ kubernetes-issue-130415
[2/100] ✓ kubernetes-issue-135198
...
[100/100] ✓ kubernetes-issue-135196

======================================================================
INGESTION SUMMARY
======================================================================
Total artifacts:   100
Ingested:          100
Skipped (dup):     0
Failed:            0
```

**Verify:**
```bash
docker-compose exec postgres psql -U postgres -d layer10 -c "SELECT COUNT(*) FROM artifacts;"
```

Expected: `100`

---

## 5. Running Extraction

### Step 5.1: Run LLM Extraction Pipeline

**In Terminal 3:**

```bash
python scripts/run_extraction.py
```

**What happens:**
- Fetches unprocessed artifacts from database
- Sends each to Gemini 2.5 Flash for extraction
- Validates entities, claims, and evidence
- Stores results in database with bitemporal tracking

**Expected output:**
```
======================================================================
LAYER10 EXTRACTION PIPELINE
======================================================================
Found 100 unprocessed artifacts to process

[1/100] Processing: kubernetes-issue-130415
  ✓ Extracted 11 entities, 22 claims

[2/100] Processing: kubernetes-issue-135198
  ✓ Extracted 13 entities, 51 claims

...

======================================================================
EXTRACTION SUMMARY
======================================================================
Total artifacts:     100
Successful:          100
Failed:              0
Total entities:      ~250-350
Total claims:        ~400-600
```

**Time:** 10-20 minutes for 100 artifacts
**Cost:** ~$0.10-0.20 in Gemini API fees

### Step 5.2: Verify Extraction Results

```bash
docker-compose exec postgres psql -U postgres -d layer10 -c "
SELECT
  (SELECT COUNT(*) FROM artifacts) as artifacts,
  (SELECT COUNT(*) FROM entities) as entities,
  (SELECT COUNT(*) FROM claims) as claims,
  (SELECT COUNT(*) FROM evidence) as evidence;
"
```

Expected results:
```
 artifacts | entities | claims | evidence
----------+----------+--------+----------
      100 | ~300     | ~500   | ~500
```

---

## 6. Testing & Verification

### Step 6.1: API Endpoints

#### Test Health Check
```bash
curl http://localhost:8000/health
```

#### Test Query Endpoint
```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query": "PodSecurityPolicy"}'
```

Expected: JSON response with entities, claims, evidence arrays.

#### Test Integrity Check
```bash
curl http://localhost:8000/api/v1/integrity
```

Expected:
```json
{
  "overall_status": "PASS",
  "checks": {
    "no_claim_without_evidence": {"passed": true, "violations": 0},
    "all_claims_have_confidence": {"passed": true, "violations": 0},
    ...
  }
}
```

### Step 6.2: Run Automated Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=backend --cov-report=html

# Run specific suites
pytest tests/unit/ -v
pytest tests/integration/ -v
```

Expected: All tests pass.

### Step 6.3: Frontend Verification (Optional)

If frontend is running:

#### Graph Display Tests

1. **Open:** http://localhost:3000
2. **Search:** Enter "Kubernetes" and click Query
3. **Verify Graph Rendering:**
   - Nodes render with correct colors (Purple=Person, Green=Component, Orange=Concept, Pink=Claim)
   - Edges connect related nodes
   - Labels are readable on nodes
   - Graph layout is organized (not clustered)

#### Interactivity Tests

4. **Click an entity node** (circle):
   - Sidebar opens with entity details
   - Shows tabs: Details, Claims, Evidence
   - Details tab shows attributes and aliases
   - Claims tab lists all claims with confidence scores

5. **Click a claim node** (pink rectangle):
   - Sidebar shows claim attribute and value
   - Confidence score displayed
   - Evidence panel shows exact quotes with source IDs

6. **Test graph interactions:**
   - **Drag nodes:** Click and drag, node moves smoothly
   - **Zoom:** Mouse wheel zooms in/out
   - **Pan:** Click and drag background to move view
   - **Clear selection:** Click background to deselect

#### Historical Query Test

7. **Click "Historical View" button** (clock icon)
8. **Select a date** (e.g., 2024-01-01)
9. **Enter query:** "PodSecurityPolicy"
10. **Click Query**
11. **Verify:** Graph shows only knowledge valid as of that date

#### Browser Console Check

12. **Open DevTools** (F12)
13. **Check Network tab:**
   - No CORS errors
   - API calls return 200 status
14. **Check Console tab:**
   - No JavaScript errors
   - No React errors

### Step 6.4: Database Schema Verification

```bash
docker-compose exec postgres psql -U postgres -d layer10
```

Run these checks:

```sql
-- 1. All tables exist
\dt

-- 2. Artifacts have required fields
SELECT author, event_timestamp, updated_timestamp
FROM artifacts LIMIT 5;

-- 3. Claims have statements
SELECT claim_id, attribute, value, statement
FROM claims LIMIT 5;

-- 4. Evidence has timestamps
SELECT claim_record_id, timestamp, quote
FROM evidence LIMIT 5;

-- 5. Bitemporal tracking exists
SELECT valid_from, valid_to, system_from, system_to
FROM entities LIMIT 5;

-- 6. Merge ledger exists
SELECT * FROM entity_merges_ledger LIMIT 5;
```

### Step 6.5: Success Checklist

- [ ] Docker running with postgres container
- [ ] 100 artifacts ingested into database
- [ ] Extraction completed (250-350 entities, 400-600 claims)
- [ ] All claims have statements
- [ ] All claims have evidence
- [ ] Evidence has timestamps and quotes
- [ ] Integrity check passes (all 6 checks)
- [ ] API health check returns 200
- [ ] Query endpoint returns results
- [ ] Automated tests pass

---

## 7. Troubleshooting

### Database Issues

**Problem:** Container won't start
```bash
# Reset database
docker-compose down -v
docker-compose up -d postgres
```

**Problem:** Schema not applied
```bash
# Manually apply schema
docker-compose exec postgres psql -U postgres -d layer10 -f /docker-entrypoint-initdb.d/001_initial_schema.up.sql
```

### API Issues

**Problem:** Port 8000 already in use
```bash
# Find process using port
# Windows:
netstat -ano | findstr :8000
# Mac/Linux:
lsof -i :8000

# Use different port
uvicorn backend.api.main:app --reload --port 8001
```

**Problem:** API key error
```bash
# Verify .env file
cat .env

# Check API key format (should start with AIza...)
```

### Extraction Issues

**Problem:** Extraction fails
- Verify API key is valid
- Check internet connection
- Verify Gemini API quota not exhausted

**Problem:** Extraction very slow
- Normal behavior: ~2-3 seconds per artifact
- 100 artifacts = 3-5 minutes total

### Frontend Issues

**Problem:** CORS errors
- CORS is configured in backend
- Restart backend after ensuring .env is loaded

**Problem:** Graph doesn't render
- Verify extraction completed successfully
- Check browser console for errors (F12)
- Clear browser cache

**Problem:** No data displayed
```bash
# Verify extraction completed
docker-compose exec postgres psql -U postgres -d layer10 -c "SELECT COUNT(*) FROM claims;"

# If 0, re-run extraction
python scripts/run_extraction.py
```

---

## Quick Reference Commands

```bash
# Start everything
docker-compose up -d postgres
uvicorn backend.api.main:app --reload

# Ingest data
python scripts/ingest_github.py
python scripts/convert_github_to_corpus.py
python scripts/ingest_corpus.py --file data/corpus/kubernetes_corpus.json

# Run extraction
python scripts/run_extraction.py

# Test
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/integrity
pytest tests/ -v

# Stop everything
docker-compose down
```

---

## Expected Final State

After completing this guide, you should have:

| Metric | Value |
|--------|-------|
| Artifacts | 100 Kubernetes issues |
| Entities | 250-350 |
| Claims | 400-600 |
| Evidence | 400-600 |
| Database Tables | 9 |
| API Endpoints | 8 working |
| Test Coverage | All tests passing |
| Integrity Status | PASS |

---

## Additional Documentation

- **Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md) - Technical deep dive
- **Specification:** [spec.md](spec.md) - System requirements
- **API Docs:** http://localhost:8000/docs - Interactive API documentation

---

**Total Time:** 30-45 minutes
**Difficulty:** Intermediate
**Result:** Fully functional memory system with extraction and visualization
