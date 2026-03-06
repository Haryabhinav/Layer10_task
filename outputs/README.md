# Layer10 Memory System - Submission Outputs

This directory contains the serialized memory store and example context packs for the Layer10 take-home project.

## Files

### 1. `memory_store.json`
Serialized export of the complete graph/memory store containing:
- **Artifacts**: Source documents (Kubernetes GitHub issues)
- **Entities**: Extracted entities (people, components, concepts)
- **Claims**: Facts/assertions with confidence scores
- **Evidence**: Source quotes supporting each claim

### 2. `example_context_packs.json`
Summarized context packs for 4 example questions:
- "What is DRA in Kubernetes?"
- "How does kubectl wait work?"
- "What are the test failures mentioned?"
- "What is PodSecurityPolicy?"

Each entry includes:
- Entity/claim/evidence counts
- Source provenance
- Sample entities and claims

### 3. `full_context_packs.json`
Complete API responses for 3 example queries with full details:
- All matching entities
- All claims with confidence scores
- All evidence with quotes and character positions
- Conflicts and provenance information

## Data Summary

**Memory Store Statistics:**
- Total Artifacts: 1
- Total Entities: 943
- Total Claims: 2,614
- Total Evidence: 2,614

**Source:**
- Repository: kubernetes/kubernetes
- Issues: 100 closed issues with comments
- Extraction Method: Google Gemini 2.5 Flash LLM

## Example Query Results

### Query: "What is DRA in Kubernetes?"
- **10 entities** found
- **139 claims** extracted
- **139 evidence** sources
- **3 provenance** documents

### Query: "How does kubectl wait work?"
- **10 entities** found
- **23 claims** extracted
- **23 evidence** sources
- **5 provenance** documents

### Query: "What are the test failures mentioned?"
- **10 entities** found
- **15 claims** extracted
- **15 evidence** sources
- **4 provenance** documents

## System Features Demonstrated

1. **Bitemporal Storage**: All data tracks valid_from/valid_to and system_from/system_to
2. **Grounded Memory**: Every claim has supporting evidence with character positions
3. **Confidence Scoring**: Claims include LLM confidence scores
4. **Conflict Detection**: System identifies conflicting claims
5. **Historical Queries**: Can query memory state at any point in time
6. **REST API**: Full CRUD and query capabilities
7. **Interactive Visualization**: Web UI with graph exploration

## API Endpoints Used

- `POST /api/v1/query` - Query the memory system
- `GET /api/v1/health` - Health check
- `GET /api/v1/integrity` - Integrity validation
- `GET /api/v1/entities/{id}` - Get entity details

## Access Points

- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Frontend Visualization**: http://localhost:3001

## Notes

- All data is extracted from real Kubernetes GitHub issues
- LLM extraction uses Google Gemini 2.5 Flash
- Database: PostgreSQL with bitemporal schema
- Backend: FastAPI with async SQLAlchemy
- Frontend: Next.js 14 with Cytoscape.js visualization
