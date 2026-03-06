'use client';

import { GitMerge, RotateCcw } from 'lucide-react';
import { MergeRecord } from '@/types';

interface MergeHistoryProps {
  merges: MergeRecord[];
}

export default function MergeHistory({ merges }: MergeHistoryProps) {
  if (merges.length === 0) {
    return (
      <div className="text-center py-4">
        <GitMerge className="mx-auto mb-2 text-muted" size={24} />
        <p className="text-muted text-sm">No merge history</p>
      </div>
    );
  }

  return (
    <div className="timeline">
      {merges.map((merge) => (
        <div key={merge.merge_id} className="timeline-item">
          <div className="card">
            <div className="flex items-start justify-between mb-2">
              <span className="text-xs text-muted">
                {new Date(merge.system_from).toLocaleString()}
              </span>
              {merge.reversed_by && (
                <span className="badge badge-warning flex items-center gap-1">
                  <RotateCcw size={10} />
                  Reversed
                </span>
              )}
            </div>

            <div className="text-sm space-y-2">
              <div className="flex items-center gap-2">
                <GitMerge size={14} className="text-primary" />
                <span className="font-mono text-xs">
                  {merge.source_entity_id.slice(0, 8)}...
                </span>
                <span className="text-muted">→</span>
                <span className="font-mono text-xs">
                  {merge.target_entity_id.slice(0, 8)}...
                </span>
              </div>

              <p className="text-muted">{merge.merge_reason}</p>

              <div className="flex items-center justify-between text-xs text-muted">
                <span>Score: {merge.merge_score.toFixed(2)}</span>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
