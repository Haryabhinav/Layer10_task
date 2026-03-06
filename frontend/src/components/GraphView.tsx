'use client';

import { useEffect, useRef, useState } from 'react';
import CytoscapeComponent from 'react-cytoscapejs';
import cytoscape, { ElementDefinition } from 'cytoscape';
import { Entity, Claim, Evidence, AmbiguousGroup } from '@/types';
import { memoryApi } from '@/lib/api';
import { Loader2, AlertCircle } from 'lucide-react';

interface GraphViewProps {
  query: string;
  asOf: Date | null;
  onSelectEntity: (entity: Entity) => void;
  onSelectClaim: (claim: Claim) => void;
  onSelectEvidence: (evidence: Evidence[]) => void;
  setConflicts: (conflicts: any[]) => void;
  setAmbiguousGroups: (groups: AmbiguousGroup[]) => void;
}

export default function GraphView({
  query,
  asOf,
  onSelectEntity,
  onSelectClaim,
  onSelectEvidence,
  setConflicts,
  setAmbiguousGroups,
}: GraphViewProps) {
  const [elements, setElements] = useState<ElementDefinition[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);

  // Load data when query changes
  useEffect(() => {
    if (query.trim()) {
      loadGraphData();
    }
  }, [query, asOf]);

  const loadGraphData = async () => {
    setLoading(true);
    setError(null);

    try {
      const data = await memoryApi.query(query, asOf || undefined);

      // Update conflicts and ambiguous groups
      setConflicts(data.conflicts || []);
      setAmbiguousGroups(data.ambiguous_groups || []);

      const graphElements = buildGraphElements(data);
      setElements(graphElements);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const buildGraphElements = (data: any): ElementDefinition[] => {
    const elements: ElementDefinition[] = [];

    // Add entity nodes
    data.entities.forEach((entity: Entity) => {
      elements.push({
        data: {
          id: entity.entity_id,
          label: entity.name,
          type: 'entity',
          entityType: entity.entity_type,
          ...entity,
        },
        classes: `entity ${entity.entity_type.toLowerCase()}`,
      });
    });

    // Add claim nodes and edges
    data.claims.forEach((claim: Claim) => {
      const claimId = claim.record_id;

      // Add claim node
      elements.push({
        data: {
          id: claimId,
          label: `${claim.attribute}: ${JSON.stringify(claim.value)}`,
          type: 'claim',
          confidence: claim.confidence,
          ...claim,
        },
        classes: 'claim',
      });

      // Add edge from entity to claim
      elements.push({
        data: {
          id: `${claim.entity_id}-${claimId}`,
          source: claim.entity_id,
          target: claimId,
          label: claim.attribute,
        },
        classes: 'edge',
      });
    });

    // Link evidence to claims (visual only)
    data.evidence.forEach((ev: Evidence) => {
      elements.push({
        data: {
          id: ev.source_id,
          label: ev.source_id,
          type: 'artifact',
        },
        classes: 'artifact',
      });

      elements.push({
        data: {
          id: `${ev.source_id}-${ev.claim_id}`,
          source: ev.source_id,
          target: ev.claim_id,
          label: 'evidence',
        },
        classes: 'evidence-edge',
      });
    });

    return elements;
  };

  const handleCyClick = (evt: cytoscape.EventObject) => {
    const target = evt.target;

    if (target === cyRef.current) {
      // Clicked on background
      return;
    }

    const data = target.data();

    if (data.type === 'entity') {
      onSelectEntity(data as Entity);
      onSelectEvidence([]);
    } else if (data.type === 'claim') {
      onSelectClaim(data as Claim);
    }
  };

  const stylesheet = [
    {
      selector: 'node',
      style: {
        'background-color': '#3b82f6',
        'label': 'data(label)',
        'color': '#e2e8f0',
        'text-valign': 'center',
        'text-halign': 'center',
        'width': 60,
        'height': 60,
        'font-size': 10,
        'text-wrap': 'wrap',
        'text-max-width': 80,
      },
    },
    {
      selector: 'node.entity',
      style: {
        'background-color': '#3b82f6',
        'shape': 'ellipse',
      },
    },
    {
      selector: 'node.entity.person',
      style: {
        'background-color': '#8b5cf6',
      },
    },
    {
      selector: 'node.entity.component',
      style: {
        'background-color': '#10b981',
      },
    },
    {
      selector: 'node.entity.concept',
      style: {
        'background-color': '#f59e0b',
      },
    },
    {
      selector: 'node.claim',
      style: {
        'background-color': '#ec4899',
        'shape': 'round-rectangle',
        'width': 80,
        'height': 40,
      },
    },
    {
      selector: 'node.artifact',
      style: {
        'background-color': '#6b7280',
        'shape': 'diamond',
        'width': 50,
        'height': 50,
      },
    },
    {
      selector: 'node:selected',
      style: {
        'border-width': 3,
        'border-color': '#fbbf24',
      },
    },
    {
      selector: 'edge',
      style: {
        'width': 2,
        'line-color': '#475569',
        'target-arrow-color': '#475569',
        'target-arrow-shape': 'triangle',
        'curve-style': 'bezier',
        'label': 'data(label)',
        'font-size': 8,
        'color': '#94a3b8',
        'text-rotation': 'autorotate',
        'text-margin-y': -10,
      },
    },
    {
      selector: 'edge.evidence-edge',
      style: {
        'line-style': 'dashed',
        'width': 1,
      },
    },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <Loader2 className="spinner mx-auto mb-4" size={40} />
          <p className="text-muted">Loading memory graph...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <AlertCircle className="mx-auto mb-4 text-error" size={40} />
          <p className="text-error mb-2">Failed to load graph</p>
          <p className="text-muted text-sm">{error}</p>
          <button
            onClick={loadGraphData}
            className="mt-4 px-4 py-2 bg-primary hover:bg-primary-hover rounded"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!query) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <p className="text-muted text-lg mb-2">Layer10 Memory System</p>
          <p className="text-muted">Enter a query to explore the knowledge graph</p>
          <p className="text-muted text-sm mt-4">
            Try searching for: "Kubernetes", "PodSecurityPolicy", "DRA", or "kubectl"
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="cy-container">
      <CytoscapeComponent
        elements={elements}
        style={{ width: '100%', height: '100%' }}
        stylesheet={stylesheet}
        layout={{
          name: 'cose',
          animate: true,
          animationDuration: 500,
          nodeRepulsion: 8000,
          idealEdgeLength: 100,
          nodeDimensionsIncludeLabels: true,
        }}
        cy={(cy) => {
          cyRef.current = cy;
          cy.on('tap', handleCyClick);
        }}
      />
    </div>
  );
}
