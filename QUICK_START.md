# 🚀 Complete Quick Start Guide - Layer10 Memory System

## 📋 Prerequisites Checklist

Before starting, ensure you have:
- [ ] **Docker and Docker Compose** installed ([Download](https://www.docker.com/products/docker-desktop))
- [ ] **Python 3.9+** installed ([Download](https://www.python.org/downloads/))
- [ ] **Node.js 18+** installed ([Download](https://nodejs.org/))
- [ ] **Google Gemini API key** ([Get from here](https://aistudio.google.com/app/apikey))
- [ ] **GitHub token** (optional - for fetching more data)

---

## 🎯 Overview: What You'll Build

A complete **grounded long-term memory system** that:
- ✅ Ingests Kubernetes GitHub issues (100 real issues)
- ✅ Extracts entities, claims, and evidence using LLM
- ✅ Stores everything in a bitemporal graph database
- ✅ Provides a REST API for querying
- ✅ Visualizes the knowledge graph in an interactive web UI

**Time to complete:** ~30-45 minutes (mostly waiting for extraction)

---

# Part 1: Initial Setup (5 minutes)

## Step 1: Configure Environment

```bash
# Copy the environment template
cp .env.example .env

# Edit .env and add your API key
# On Windows: notepad .env
# On Mac/Linux: nano .env
```

**Required in `.env`:**
```bash
GEMINI_API_KEY=your_actual_api_key_here
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/layer10
```

**✓ Verify:** Check `.env` file exists and has your API key

```bash
# Check on Mac/Linux
cat .env

# Check on Windows
type .env
```

---

## Step 2: Install Dependencies

```bash
# Install Python dependencies
pip install -r requirements.txt

# Install frontend dependencies
cd frontend
npm install
cd ..
```

**✓ Verify:**
```bash
python --version  # Should be 3.9+
node --version    # Should be 18+
npm --version     # Should be 9+
```

---

## Step 3: Start Database

```bash
# Start PostgreSQL container
docker-compose up -d postgres
```

**Expected Output:**
```
[+] Running 1/1
 ✔ Container layer10-postgres-1  Started
```

**✓ Verify database is running:**
```bash
docker-compose ps
```

You should see `postgres` with status `Up`.

**✓ Verify schema was applied:**
```bash
docker-compose exec postgres psql -U postgres -d layer10 -c "\dt"
```

**Expected Tables:**
```
artifacts              entity_aliases         claims
entities               entity_merges_ledger   evidence
extraction_runs        claim_disputes         system_events
```

---

# Part 2: Ingest Data (5 minutes)

## Step 4: Fetch Sample Data (Kubernetes Issues)

```bash
# Fetch 100 real issues from kubernetes/kubernetes repository
python scripts/ingest_github.py
```

**What it does:** Downloads real GitHub issues with comments

**Expected Output:**
```
Fetching issues from kubernetes/kubernetes...
Fetched 100 issues with 1341 comments
Saved to: data/corpus/kubernetes_issues.json
```

**✓ Verify:**
```bash
# Windows
dir data\corpus\kubernetes_issues.json

# Mac/Linux
ls -lh data/corpus/kubernetes_issues.json
```

---

## Step 5: Convert to Corpus Format

```bash
# Convert GitHub issues to artifact format
python scripts/convert_github_to_corpus.py
```

**What it does:** Converts issues to artifacts with author/timestamps

**Expected Output:**
```
Reading data/corpus/kubernetes_issues.json...
Converting 100 issues to artifact format...
Conversion complete!
  Input:  100 issues
  Output: 100 artifacts
  Saved to: data/corpus/kubernetes_corpus.json
```

**✓ Verify corpus has required fields:**
```bash
# View first few lines (Mac/Linux)
head -30 data/corpus/kubernetes_corpus.json

# Windows PowerShell
Get-Content data\corpus\kubernetes_corpus.json -Head 30
```

Look for: `"author"`, `"event_timestamp"`, `"updated_timestamp"`

---

# Part 3: Start Backend & Ingest (5 minutes)

## Step 6: Start the Backend API

**Open Terminal 1** and run:
```bash
uvicorn backend.api.main:app --reload --host 0.0.0.0 --port 8000
```

**Expected Output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete.
```

**✓ Verify API is running:**
```bash
curl http://localhost:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-03-06T...",
  "version": "1.0.0"
}
```

---

## Step 7: Ingest Corpus into Database

**Open Terminal 2** and run:
```bash
python scripts/ingest_corpus.py --file data/corpus/kubernetes_corpus.json
```

**Expected Output:**
```
Reading corpus file: data/corpus/kubernetes_corpus.json
Found 100 artifacts to ingest
Source: github.com/kubernetes/kubernetes

[1/100] ✓ kubernetes-issue-12345
[2/100] ✓ kubernetes-issue-12346
...
[100/100] ✓ kubernetes-issue-12444

INGESTION SUMMARY
Total artifacts:   100
Ingested:          100
Skipped (dup):     0
Failed:            0
```

**✓ Verify in database:**
```bash
docker-compose exec postgres psql -U postgres -d layer10 -c "SELECT COUNT(*) FROM artifacts;"
```

Expected: `100`

---

# Part 4: Run Extraction (10-20 minutes)

## Step 8: Extract Knowledge using LLM

**In Terminal 2**, run:
```bash
python scripts/run_extraction.py
```

**What it does:** Uses Gemini 2.5 Flash to extract entities, claims, and evidence

**Expected Output:**
```
======================================================================
LAYER10 EXTRACTION PIPELINE
======================================================================
Started: 2025-03-06T...

Found 100 artifacts to process

[1/100] Processing: kubernetes-issue-12345
  ✓ Extracted 3 entities, 5 claims

[2/100] Processing: kubernetes-issue-12346
  ✓ Extracted 2 entities, 4 claims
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

**⚠️ Note:** This takes 10-20 minutes and consumes Gemini API quota

**✓ Verify extraction results:**
```bash
# Check counts
docker-compose exec postgres psql -U postgres -d layer10 -c "
SELECT
  (SELECT COUNT(*) FROM artifacts) as artifacts,
  (SELECT COUNT(*) FROM entities) as entities,
  (SELECT COUNT(*) FROM claims) as claims,
  (SELECT COUNT(*) FROM evidence) as evidence;
"
```

Expected: 100 artifacts, ~250-350 entities, ~400-600 claims

---

# Part 5: Test Backend API (5 minutes)

## Step 9: Interactive API Documentation

Open in browser:
```
http://localhost:8000/docs
```

**What you can do:**
- Try all endpoints interactively
- See request/response schemas
- Execute API calls directly

---

## Step 10: Test Query Endpoint

### Test 10.1: Basic Query
```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query": "PodSecurityPolicy"}'
```

**Expected Response:**
```json
{
  "entities": [
    {
      "entity_id": "uuid",
      "name": "PodSecurityPolicy",
      "entity_type": "Component",
      "attributes": {...},
      "claims": [...]
    }
  ],
  "claims": [...],
  "evidence": [...],
  "conflicts": [],
  "provenance": ["kubernetes-issue-xxx"]
}
```

---

### Test 10.2: Get Entity Details

First, get an entity ID:
```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Kubernetes"}' | grep -o '"entity_id": "[^"]*"' | head -1
```

Then use that ID:
```bash
curl http://localhost:8000/api/v1/entities/{entity_id}
```

**Expected Response:**
```json
{
  "entity_id": "uuid",
  "name": "Kubernetes",
  "entity_type": "Concept",
  "attributes": {
    "type": "container orchestrator"
  },
  "claims": [
    {
      "claim_id": "uuid",
      "attribute": "type",
      "value": "container orchestrator",
      "confidence": 0.95,
      "statement": "Kubernetes is a container orchestrator"
    }
  ]
}
```

---

### Test 10.3: Integrity Check

```bash
curl http://localhost:8000/api/v1/integrity
```

**Expected Response:**
```json
{
  "timestamp": "2025-03-06T...",
  "overall_status": "PASS",
  "checks": {
    "no_claim_without_evidence": {
      "check_name": "no_claim_without_evidence",
      "passed": true,
      "violations": 0
    },
    "no_entity_without_source": {...},
    "all_claims_have_confidence": {...}
  }
}
```

---

# Part 6: Frontend Visualization (10 minutes)

## Step 11: Start the Frontend

**Open Terminal 3** and run:
```bash
cd frontend
npm run dev
```

**Expected Output:**
```
  ▲ Next.js 14.2.0
  - Local:        http://localhost:3000
  - Network:      http://192.168.x.x:3000
  - Ready in 2.3s
```

---

## Step 12: Open Visualization UI

Open in browser:
```
http://localhost:3000
```

**What you should see:**
- Header with "Layer10 Memory System" title
- Search box with "Query" button
- "Historical View" button
- Sidebar with legend and tips
- Main area with "Enter a query to explore the knowledge graph"

---

## Step 13: Test Frontend Features

### Test 13.1: Query and Display Graph

1. **Enter search query** in the search box: `Kubernetes`
2. **Click "Query" button**
3. **You should see:**
   - Graph with colored nodes (entities) and rectangles (claims)
   - Nodes connected by edges
   - Graph is interactive (drag, zoom)

**Graph Legend:**
| Color/Shape | Type |
|-------------|------|
| 🔵 Purple Circle | Person |
| 🟢 Green Circle | Component |
| 🟠 Orange Circle | Concept |
| 🟣 Pink Rectangle | Claim |
| ⚫ Gray Diamond | Artifact |

---

### Test 13.2: Click Entities

1. **Click on any entity node** (circle)
2. **Sidebar should show:**
   - Entity name and type badge
   - Three tabs: Details, Claims, Evidence
   - Under "Details": Attributes and aliases
   - Under "Claims": List of claims with confidence scores
   - Under "Evidence": Supporting quotes

**Example screenshot of what to look for:**
```
┌─────────────────────────────────┐
│ Entity Details              [X] │
├─────────────────────────────────┤
│ PodSecurityPolicy               │
│ [Component]                     │
├─────────────────────────────────┤
│ [Details] [Claims] [Evidence]   │
├─────────────────────────────────┤
│ Attributes                      │
│ status: deprecated              │
│ version: 1.25                   │
│                                 │
│ Claims (5)                      │
│ ✓ 95%  deprecated: true        │
│ ✓ 88%  removed_in: "1.25"      │
└─────────────────────────────────┘
```

---

### Test 13.3: Click Claims

1. **Click on any claim node** (pink rectangle)
2. **Sidebar should show:**
   - Claim attribute and value
   - Confidence score with icon
   - Supporting evidence panel with:
     - Source ID (e.g., kubernetes-issue-12345)
     - Character positions
     - Exact quote from source

**Evidence example:**
```
┌─────────────────────────────────┐
│ Claim Details                [X] │
├─────────────────────────────────┤
│ deprecated                      │
│ Value: true                     │
│ Confidence: 95% ✓               │
├─────────────────────────────────┤
│ Supporting Evidence (2)         │
├─────────────────────────────────┤
│ 📄 kubernetes-issue-12345       │
│ chars 142-157                   │
│ "PodSecurityPolicy is           │
│  deprecated as of v1.25"        │
└─────────────────────────────────┘
```

---

### Test 13.4: Test Graph Interactivity

**Try these interactions:**

| Action | How | Expected Result |
|--------|-----|-----------------|
| **Drag nodes** | Click and drag any node | Node moves, layout adjusts |
| **Zoom** | Mouse wheel or pinch | Graph zooms in/out |
| **Pan** | Click and drag background | View moves around graph |
| **Select multiple** | Shift+click nodes | Multiple nodes highlight |
| **Clear selection** | Click background | Selection cleared |

---

### Test 13.5: Test Historical Queries

1. **Click "Historical View" button** (clock icon)
2. **Date picker appears**
3. **Select a date** (e.g., 2024-01-01)
4. **Enter query:** `PodSecurityPolicy`
5. **Click "Query"**

**Expected:** Graph shows only knowledge valid as of that date

---

## Step 14: Verify All Frontend Features

Use this checklist:

### Graph Display
- [ ] Nodes render with correct colors/shapes
- [ ] Edges connect related nodes
- [ ] Labels are readable on nodes
- [ ] Graph layout is organized (not all nodes on top of each other)

### Interactivity
- [ ] Clicking entity nodes shows details in sidebar
- [ ] Clicking claim nodes shows evidence
- [ ] Dragging nodes works smoothly
- [ ] Zooming in/out works
- [ ] Panning the graph works

### Sidebar
- [ ] Entity details display correctly
- [ ] Claims list shows all claims
- [ ] Evidence panel shows exact quotes
- [ ] Close button (X) works
- [ ] Tabs switch correctly (Details → Claims → Evidence)

### Search
- [ ] Search box accepts text
- [ ] Query button triggers graph update
- [ ] Results appear for various queries
- [ ] No CORS errors in browser console (F12)

### Historical View
- [ ] Historical view button shows date picker
- [ ] Date picker accepts dates
- [ ] Querying with date filters results
- [ ] Clear filter button works

---

# Part 7: Advanced Testing (Optional)

## Step 15: Test Entity Merging

```bash
# Get two entity IDs from a query
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Kubernetes"}' | jq '.entities[:2].entity_id'
```

```bash
# Merge them
curl -X POST "http://localhost:8000/api/v1/merges?source_entity_id={source_id}&target_entity_id={target_id}&reason=Test%20merge"
```

**Expected:**
```json
{
  "merge_id": "uuid",
  "source_entity_id": "uuid",
  "target_entity_id": "uuid",
  "status": "merged"
}
```

---

## Step 16: Test Merge Undo

```bash
# Use the merge_id from above
curl -X POST http://localhost:8000/api/v1/merges/{merge_id}/undo
```

**Expected:**
```json
{
  "merge_id": "uuid",
  "status": "undone"
}
```

---

# Part 8: Verification & Validation

## Step 17: Complete Database Verification

```bash
# Connect to database
docker-compose exec postgres psql -U postgres -d layer10
```

**Run these queries:**

```sql
-- 1. Check all tables exist
\dt

-- 2. Verify artifacts have required fields
SELECT author, event_timestamp, updated_timestamp
FROM artifacts
LIMIT 5;

-- 3. Verify claims have statements
SELECT claim_id, attribute, value, statement
FROM claims
LIMIT 5;

-- 4. Verify evidence has timestamps and quotes
SELECT claim_record_id, timestamp, quote
FROM evidence
LIMIT 5;

-- 5. View a sample claim with evidence
SELECT
  c.attribute,
  c.value,
  c.statement,
  e.quote,
  e.char_start,
  e.char_end
FROM claims c
JOIN evidence e ON e.claim_record_id = c.record_id
LIMIT 3;
```

---

## Step 18: Browser Console Verification

Open browser console (F12) and check:

### Network Tab
- [ ] No CORS errors
- [ ] API calls return 200 status
- [ ] Response times are reasonable (< 2s)

### Console Tab
- [ ] No JavaScript errors
- [ ] No React errors
- [ ] No Cytoscape errors

### Application Tab (Local Storage)
- [ ] Check if any data is cached
- [ ] Clear cache if needed for retesting

---

## Step 19: Final Success Checklist

### Backend
- [ ] Database running (postgres container Up)
- [ ] API accessible (http://localhost:8000/health returns 200)
- [ ] 100 artifacts ingested
- [ ] Extraction completed (check extraction_runs table)
- [ ] Can query memory
- [ ] Claims have statements
- [ ] Evidence has timestamps and quotes
- [ ] Integrity check passes

### Frontend
- [ ] Frontend running (http://localhost:3000 loads)
- [ ] Graph visualization works
- [ ] Entity details display correctly
- [ ] Claims with statements visible
- [ ] Evidence with quotes displayed
- [ ] All graph interactions work (click, drag, zoom)
- [ ] Historical queries work
- [ ] No CORS errors
- [ ] No console errors

### End-to-End
- [ ] Can search for "Kubernetes" and see results
- [ ] Can click entities and view details
- [ ] Can click claims and view evidence
- [ ] Can use historical view
- [ ] Entire pipeline works (ingest → extract → query → visualize)

---

# 🐛 Troubleshooting

## Database Issues

**Problem:** Database won't start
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

---

## API Issues

**Problem:** Port 8000 already in use
```bash
# Windows
netstat -ano | findstr :8000

# Mac/Linux
lsof -i :8000

# Kill process or use different port
uvicorn backend.api.main:app --reload --port 8001
```

**Problem:** API health check fails
```bash
# Check if backend is running
curl http://localhost:8000/health

# Check backend logs for errors
# Look in the terminal where uvicorn is running
```

---

## Extraction Issues

**Problem:** Extraction fails with API key error
```bash
# Verify API key is set
echo $GEMINI_API_KEY  # Mac/Linux
echo %GEMINI_API_KEY% # Windows

# Check .env file
cat .env

# Verify key format (should start with 'AIza...')
```

**Problem:** Extraction is very slow
- Normal behavior - LLM extraction takes time
- ~2-3 seconds per artifact
- 100 artifacts = ~3-5 minutes total

---

## Frontend Issues

**Problem:** Frontend won't start
```bash
cd frontend
rm -rf node_modules package-lock.json .next
npm install
npm run dev
```

**Problem:** CORS errors in browser
- **Already fixed!** CORS is now configured in backend
- If you still see errors, restart backend:
  ```bash
  # Stop backend (Ctrl+C) and restart
  uvicorn backend.api.main:app --reload
  ```

**Problem:** Graph doesn't render
1. Check browser console (F12) for errors
2. Verify extraction completed successfully
3. Try a different query term
4. Clear browser cache and reload

**Problem:** No data displayed
```bash
# Verify extraction completed
docker-compose exec postgres psql -U postgres -d layer10 -c "SELECT COUNT(*) FROM claims;"

# Should return > 0

# If 0, run extraction again
python scripts/run_extraction.py
```

---

## Quick Reference Commands

```bash
# Start everything
docker-compose up -d postgres
uvicorn backend.api.main:app --reload
cd frontend && npm run dev

# Ingest and extract
python scripts/ingest_github.py
python scripts/convert_github_to_corpus.py
python scripts/ingest_corpus.py --file data/corpus/kubernetes_corpus.json
python scripts/run_extraction.py

# Test endpoints
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/integrity
curl -X POST http://localhost:8000/api/v1/query -H "Content-Type: application/json" -d '{"query": "test"}'

# Check database
docker-compose exec postgres psql -U postgres -d layer10 -c "SELECT COUNT(*) FROM artifacts;"

# Stop everything
docker-compose down
# Press Ctrl+C in backend terminal
# Press Ctrl+C in frontend terminal
```

---

# 📊 Expected Results Summary

After completing this guide, you should have:

| Metric | Expected |
|--------|----------|
| **Artifacts** | 100 Kubernetes issues |
| **Entities** | ~250-350 extracted |
| **Claims** | ~400-600 with statements |
| **Evidence** | ~400-600 with quotes |
| **Database** | All 9 tables present |
| **API** | All endpoints working |
| **Frontend** | Graph visualization working |
| **Integrity** | All checks passing |

---

# 🎓 What You've Learned

By completing this guide, you've:
1. ✅ Set up a complete memory system infrastructure
2. ✅ Ingested real-world data (Kubernetes issues)
3. ✅ Extracted structured knowledge using LLM
4. ✅ Stored data in a bitemporal graph database
5. ✅ Queried the memory system via REST API
6. ✅ Visualized knowledge in an interactive graph UI
7. ✅ Tested all features from A to Z

---

# 📞 Need More Help?

1. **API Documentation:** http://localhost:8000/docs
2. **Check Logs:** Look in terminal where backend is running
3. **Database Logs:** `docker-compose logs postgres`
4. **Frontend Console:** Open browser DevTools (F12)
5. **Verify Setup:** Run integrity check at `/api/v1/integrity`

---

**Total Time:** ~30-45 minutes
**Difficulty:** Intermediate
**Result:** Fully functional memory system with visualization UI

🎉 **Congratulations!** You now have a complete grounded long-term memory system running end-to-end!
