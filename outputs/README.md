# Layer10 Output Files

This directory contains exported outputs from the Layer10 Memory System demonstration.

## Files

### 1. `memory_store.json`
A complete serialized snapshot of the knowledge graph demonstrating:
- **Artifacts**: Source documents with metadata (author, timestamps, content hashes)
- **Entities**: People, Components, and Concepts extracted from sources
- **Claims**: Facts about entities with confidence scores and statements
- **Evidence**: Exact quotes linking claims to source material
- **Entity Merges**: Records of entity canonicalization operations
- **Statistics**: Summary counts and breakdowns by type

**Key Features Demonstrated:**
- Bitemporal tracking (`valid_from/to` and `system_from/to` timestamps)
- Evidence grounding (every claim has source quotes)
- Immutable ledger pattern (superseded_by links)
- Confidence scoring
- Entity type classification

### 2. `example_context_packs.json`
Example retrieved context packs for sample questions demonstrating the retrieval system.

**Questions Demonstrated:**
1. "What issues are related to CSR (Certificate Signing Request) creation?"
2. "What are the known problems with klog and vmodule?"
3. "What is KEP-3926 about?"
4. "What DRA (Dynamic Resource Allocation) issues exist?"
5. "What flaky tests exist in Kubernetes integration tests?"

**Each Context Pack Contains:**
- Matching entities with attributes
- Related claims with confidence scores
- Evidence excerpts with character positions
- Conflict detection (contradictory facts)
- Provenance tracking (source document IDs)

## Data Structure

### Entity Types
- **Person**: Authors, reviewers, contributors
- **Component**: Software components, APIs, features
- **Concept**: Abstract ideas, projects, initiatives

### Claim Structure
```json
{
  "claim_id": "uuid",
  "entity_id": "uuid",
  "attribute": "string",
  "value": "any",
  "confidence": 0.0-1.0,
  "statement": "human-readable sentence",
  "valid_from": "ISO8601 timestamp",
  "system_from": "ISO8601 timestamp"
}
```

### Evidence Structure
```json
{
  "evidence_id": "uuid",
  "claim_record_id": "uuid",
  "artifact_id": "uuid",
  "quote": "exact text from source",
  "char_start": 0,
  "char_end": 100,
  "source_id": "kubernetes-issue-12345"
}
```

## Bitemporal Tracking

The Layer10 system tracks two time dimensions:

### Validity Time
When something is actually true in the real world
- Example: "PSP deprecated on June 13, 2024"
- Before: `valid_to = NULL`, after: `valid_to = "2024-06-13"`

### System Time
When we learned about it
- Example: "We learned about deprecation on Sept 1, 2024"
- Before: `system_to = NULL`, after: `system_to = "2024-09-01"`

**Why both?** To answer "What did we believe when we made decision X?"

## Using These Outputs

### Load into Python
```python
import json

with open('outputs/memory_store.json') as f:
    store = json.load(f)

print(f"Entities: {len(store['entities'])}")
print(f"Claims: {len(store['claims'])}")
```

### Query Context Packs
```python
with open('outputs/example_context_packs.json') as f:
    packs = json.load(f)

for pack in packs['context_packs']:
    print(f"{pack['question']}")
    print(f"  Entities: {pack['result_summary']['entities_found']}")
    print(f"  Claims: {pack['result_summary']['claims_found']}")
```

### Visualize Graph Structure
```python
import networkx as nx
import matplotlib.pyplot as plt

G = nx.DiGraph()

# Add entities as nodes
for entity in store['entities']:
    G.add_node(entity['name'], type=entity['entity_type'])

# Add claims as edges with evidence
for claim in store['claims']:
    entity = next(e for e in store['entities']
                  if e['entity_id'] == claim['entity_id'])
    G.add_edge(entity['name'], claim['value'],
               label=claim['attribute'])

nx.draw(G, with_labels=True)
plt.show()
```

## Regenerating Outputs

To regenerate these files with fresh data:

1. Start the database and backend:
```bash
docker-compose up -d postgres
uvicorn backend.api.main:app --reload
```

2. Ingest corpus data:
```bash
python scripts/ingest_corpus.py --file data/corpus/kubernetes_corpus.json
```

3. Run extraction:
```bash
python scripts/run_extraction.py
```

4. Export memory store:
```bash
python scripts/export_memory_store.py -o outputs/memory_store.json
```

5. Generate context packs:
```bash
python scripts/generate_context_packs.py -o outputs/example_context_packs.json
```

## Statistics Reference

For a typical ingestion of 100 Kubernetes issues:

| Metric | Expected Range |
|--------|----------------|
| Artifacts | 100 |
| Entities | 250-350 |
| Claims | 400-600 |
| Evidence | 400-600 |
| Entity Types | ~15 Components, ~10 Persons, ~5 Concepts |
| High Confidence Claims | ~85% |
| Medium Confidence Claims | ~15% |
| Low Confidence Claims | ~0% (filtered out) |

## Notes

- These are **sample outputs** for demonstration purposes
- Real outputs will vary based on corpus data and extraction quality
- The bitemporal example shows a hypothetical PodSecurityPolicy deprecation scenario
- All UUIDs are examples for illustration
- The corpus source is real Kubernetes issues from kubernetes/kubernetes repository

## Further Reading

- [SYSTEM_DESIGN.md](../SYSTEM_DESIGN.md) - Complete system architecture
- [REPRODUCIBILITY_GUIDE.md](../REPRODUCIBILITY_GUIDE.md) - How to run the system
- [README.md](../README.md) - Project overview
