'use client';

import { AlertTriangle, CheckCircle, Scale } from 'lucide-react';
import { AmbiguousGroup } from '@/types';

interface ConflictPanelProps {
  conflicts: any[];
  ambiguousGroups: AmbiguousGroup[];
}

export default function ConflictPanel({ conflicts, ambiguousGroups }: ConflictPanelProps) {
  if (conflicts.length === 0 && ambiguousGroups.length === 0) {
    return (
      <div className="text-center py-4">
        <Scale className="mx-auto mb-2 text-muted" size={24} />
        <p className="text-muted text-sm">No conflicts detected</p>
        <p className="text-muted text-xs mt-1">All claims are consistent</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Ambiguous Groups - Detailed View */}
      {ambiguousGroups.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <AlertTriangle size={14} className="text-warning" />
            Conflicting Claims ({ambiguousGroups.length})
          </h3>

          {ambiguousGroups.map((group, idx) => (
            <div key={idx} className="card border-l-4 border-l-warning">
              <div className="text-xs text-muted mb-2">
                {group.attribute}
              </div>

              <div className="space-y-2">
                {group.options.map((option, optIdx) => (
                  <div
                    key={optIdx}
                    className={`p-2 rounded ${
                      optIdx === 0
                        ? 'bg-primary/10 border border-primary/30'
                        : 'bg-surface'
                    }`}
                  >
                    <div className="flex items-start justify-between mb-1">
                      <span className="text-sm font-mono font-medium">
                        {typeof option.value === 'object'
                          ? JSON.stringify(option.value, null, 2)
                          : String(option.value)}
                      </span>

                      <div className="flex items-center gap-1" title={`Confidence: ${(option.confidence * 100).toFixed(0)}%`}>
                        {option.confidence >= 0.7 ? (
                          <CheckCircle size={12} className="text-success" />
                        ) : (
                          <AlertTriangle size={12} className="text-warning" />
                        )}
                        <span className="text-xs text-muted">
                          {(option.confidence * 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>

                    {option.statement && (
                      <p className="text-xs text-muted italic mt-1">
                        "{option.statement}"
                      </p>
                    )}

                    <div className="text-xs text-muted mt-1">
                      {option.supporting_claims} claim{option.supporting_claims !== 1 ? 's' : ''}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Simple Conflicts List */}
      {conflicts.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold mb-2 text-muted">
            Conflict Summary
          </h3>

          {conflicts.map((conflict, idx) => (
            <div key={idx} className="text-sm p-2 bg-surface rounded mb-1">
              <span className="font-medium">{conflict.attribute}:</span>
              <span className="text-muted ml-2">
                {conflict.conflicting_values.join(' vs ')}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Help Text */}
      <div className="text-xs text-muted bg-surface p-2 rounded">
        <strong>Tip:</strong> When multiple conflicting claims exist, review the
        statements and evidence to determine which is most accurate or current.
      </div>
    </div>
  );
}
