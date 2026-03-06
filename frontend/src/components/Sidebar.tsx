'use client';

import { useEffect, useState } from 'react';
import { X, GitMerge, AlertTriangle, FileText, Clock, Scale } from 'lucide-react';
import { Entity, Claim, Evidence, EntityDetail, AmbiguousGroup } from '@/types';
import { memoryApi } from '@/lib/api';
import EntityCard from './EntityCard';
import ClaimCard from './ClaimCard';
import EvidencePanel from './EvidencePanel';
import ConflictPanel from './ConflictPanel';

interface SidebarProps {
  selectedEntity: Entity | null;
  selectedClaim: Claim | null;
  selectedEvidence: Evidence[];
  conflicts: any[];
  ambiguousGroups: AmbiguousGroup[];
  onCloseEntity: () => void;
  onCloseClaim: () => void;
}

export default function Sidebar({
  selectedEntity,
  selectedClaim,
  selectedEvidence,
  conflicts,
  ambiguousGroups,
  onCloseEntity,
  onCloseClaim,
}: SidebarProps) {
  const [entityDetail, setEntityDetail] = useState<EntityDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<'details' | 'claims' | 'merges' | 'evidence' | 'conflicts'>('details');

  useEffect(() => {
    if (selectedEntity) {
      loadEntityDetail(selectedEntity.entity_id);
    }
  }, [selectedEntity]);

  const loadEntityDetail = async (entityId: string) => {
    setLoading(true);
    try {
      const detail = await memoryApi.getEntity(entityId);
      setEntityDetail(detail);
    } catch (err) {
      console.error('Failed to load entity details:', err);
    } finally {
      setLoading(false);
    }
  };

  if (!selectedEntity && !selectedClaim) {
    const hasConflicts = conflicts.length > 0 || ambiguousGroups.length > 0;

    return (
      <aside className="w-96 bg-card border-r border-border overflow-y-auto">
        <div className="p-6">
          <h2 className="text-lg font-semibold mb-4">Memory Inspector</h2>
          <p className="text-muted text-sm">
            Select an entity or claim from the graph to inspect details
          </p>

          {/* Show conflicts/ambiguity indicator if present */}
          {hasConflicts && (
            <div className="mb-4 p-3 bg-warning/10 border border-warning/30 rounded">
              <div className="flex items-center gap-2 mb-2">
                <AlertTriangle size={16} className="text-warning" />
                <span className="text-sm font-medium text-warning">
                  {ambiguousGroups.length} Ambiguous Topic{ambiguousGroups.length !== 1 ? 's' : ''}
                </span>
              </div>
              <p className="text-xs text-muted">
                Click the conflicts tab to review conflicting claims
              </p>
            </div>
          )}

          <div className="mt-6 space-y-4">
            <div className="card">
              <h3 className="card-header">
                <span>Legend</span>
              </h3>
              <div className="space-y-2 text-sm">
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-[#8b5cf6]"></div>
                  <span>Person</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-[#10b981]"></div>
                  <span>Component</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-[#f59e0b]"></div>
                  <span>Concept</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded bg-[#ec4899]"></div>
                  <span>Claim</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rotate-45 bg-[#6b7280]"></div>
                  <span>Artifact</span>
                </div>
              </div>
            </div>

            <div className="card">
              <h3 className="card-header">Graph Features</h3>
              <ul className="text-sm space-y-2 text-muted">
                <li>• Click entities to view details</li>
                <li>• Click claims to see evidence</li>
                <li>• Drag nodes to rearrange</li>
                <li>• Scroll to zoom</li>
                {hasConflicts && <li>• Check conflicts tab for ambiguity</li>}
              </ul>
            </div>

            {hasConflicts && (
              <div className="card">
                <h3 className="card-header flex items-center gap-2">
                  <Scale size={14} />
                  <span>Conflicts Detected</span>
                </h3>
                <p className="text-xs text-muted">
                  Found {conflicts.length} conflict{conflicts.length !== 1 ? 's' : ''} with
                  {ambiguousGroups.length} ambiguous topic{ambiguousGroups.length !== 1 ? 's' : ''}
                </p>
                <button
                  onClick={() => setTab('conflicts')}
                  className="w-full mt-2 px-3 py-2 text-sm bg-warning hover:bg-warning/90 rounded text-warning-foreground font-medium"
                >
                  Review Conflicts
                </button>
              </div>
            )}
          </div>
        </div>
      </aside>
    );
  }

  return (
    <aside className="w-96 bg-card border-r border-border overflow-y-auto">
      {selectedEntity && (
        <>
          <div className="sticky top-0 bg-card border-b border-border px-4 py-3 flex items-center justify-between z-10">
            <h2 className="text-lg font-semibold">Entity Details</h2>
            <button
              onClick={onCloseEntity}
              className="p-1 hover:bg-surface rounded"
              title="Close"
            >
              <X size={18} />
            </button>
          </div>

          <div className="p-4">
            {/* Entity Header */}
            <EntityCard entity={selectedEntity} detail={entityDetail} loading={loading} />

            {/* Tabs */}
            <div className="flex border-b border-border mt-4 mb-4 overflow-x-auto">
              <button
                onClick={() => setTab('details')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  tab === 'details'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-muted hover:text-foreground'
                }`}
              >
                Details
              </button>
              <button
                onClick={() => setTab('claims')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  tab === 'claims'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-muted hover:text-foreground'
                }`}
              >
                Claims ({entityDetail?.claims.length || 0})
              </button>
              <button
                onClick={() => setTab('evidence')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  tab === 'evidence'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-muted hover:text-foreground'
                }`}
              >
                Evidence
              </button>
              {(conflicts.length > 0 || ambiguousGroups.length > 0) && (
                <button
                  onClick={() => setTab('conflicts')}
                  className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors whitespace-nowrap flex items-center gap-1 ${
                    tab === 'conflicts'
                      ? 'border-warning text-warning'
                      : 'border-transparent text-muted hover:text-foreground'
                  }`}
                >
                  <Scale size={14} />
                  Conflicts ({conflicts.length})
                </button>
              )}
            </div>

            {/* Tab Content */}
            {tab === 'details' && entityDetail && (
              <div className="space-y-4">
                {/* Attributes */}
                {entityDetail.attributes && Object.keys(entityDetail.attributes).length > 0 && (
                  <div>
                    <h3 className="text-sm font-semibold mb-2 text-muted">Attributes</h3>
                    <div className="space-y-2">
                      {Object.entries(entityDetail.attributes).map(([key, value]) => (
                        <div key={key} className="flex justify-between text-sm">
                          <span className="text-muted">{key}:</span>
                          <span className="font-medium">{JSON.stringify(value)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Aliases */}
                {entityDetail.aliases && entityDetail.aliases.length > 0 && (
                  <div>
                    <h3 className="text-sm font-semibold mb-2 text-muted flex items-center gap-2">
                      <GitMerge size={14} />
                      Known Aliases
                    </h3>
                    <div className="space-y-1">
                      {entityDetail.aliases.map((alias, idx) => (
                        <div key={idx} className="text-sm bg-surface px-3 py-2 rounded">
                          {alias}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {tab === 'claims' && entityDetail && (
              <div className="space-y-3">
                {entityDetail.claims.length > 0 ? (
                  entityDetail.claims.map((claim) => (
                    <ClaimCard key={claim.record_id} claim={claim} />
                  ))
                ) : (
                  <p className="text-muted text-sm text-center py-4">No claims found</p>
                )}
              </div>
            )}

            {tab === 'evidence' && selectedEvidence.length > 0 && (
              <EvidencePanel evidence={selectedEvidence} />
            )}

            {tab === 'conflicts' && (conflicts.length > 0 || ambiguousGroups.length > 0) && (
              <ConflictPanel
                conflicts={conflicts}
                ambiguousGroups={ambiguousGroups}
              />
            )}
          </div>
        </>
      )}

      {selectedClaim && !selectedEntity && (
        <>
          <div className="sticky top-0 bg-card border-b border-border px-4 py-3 flex items-center justify-between z-10">
            <h2 className="text-lg font-semibold">Claim Details</h2>
            <button
              onClick={onCloseClaim}
              className="p-1 hover:bg-surface rounded"
              title="Close"
            >
              <X size={18} />
            </button>
          </div>

          <div className="p-4">
            <ClaimCard claim={selectedClaim} showFull />

            {selectedEvidence.length > 0 && (
              <div className="mt-4">
                <h3 className="text-sm font-semibold mb-3 text-muted flex items-center gap-2">
                  <FileText size={14} />
                  Supporting Evidence ({selectedEvidence.length})
                </h3>
                <EvidencePanel evidence={selectedEvidence} />
              </div>
            )}
          </div>
        </>
      )}
    </aside>
  );
}
