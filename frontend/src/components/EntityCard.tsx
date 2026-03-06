'use client';

import { Entity, EntityDetail } from '@/types';
import { Badge } from 'lucide-react';

interface EntityCardProps {
  entity: Entity;
  detail?: EntityDetail | null;
  loading?: boolean;
}

export default function EntityCard({ entity, detail, loading }: EntityCardProps) {
  const getEntityTypeColor = (type: string) => {
    switch (type) {
      case 'Person':
        return 'bg-[#8b5cf6]';
      case 'Component':
        return 'bg-[#10b981]';
      case 'Concept':
        return 'bg-[#f59e0b]';
      default:
        return 'bg-[#6b7280]';
    }
  };

  return (
    <div className="card">
      <div className="flex items-start justify-between mb-3">
        <div>
          <h3 className="text-lg font-semibold">{entity.name}</h3>
          <span className={`inline-block mt-1 px-2 py-0.5 rounded text-xs text-white ${getEntityTypeColor(entity.entity_type)}`}>
            {entity.entity_type}
          </span>
        </div>
      </div>

      {loading ? (
        <div className="text-sm text-muted">Loading details...</div>
      ) : detail ? (
        <div className="space-y-2 text-sm">
          {detail.attributes && Object.keys(detail.attributes).length > 0 && (
            <div>
              <span className="text-muted text-xs uppercase tracking-wide">Attributes</span>
              <div className="mt-1 space-y-1">
                {Object.entries(detail.attributes).slice(0, 3).map(([key, value]) => (
                  <div key={key} className="flex justify-between">
                    <span className="text-muted">{key}:</span>
                    <span className="font-medium">{String(value).slice(0, 30)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {detail.claims && (
            <div className="flex items-center justify-between">
              <span className="text-muted">Claims:</span>
              <span className="font-semibold">{detail.claims.length}</span>
            </div>
          )}
        </div>
      ) : (
        <div className="text-sm text-muted">
          <p>Entity ID: {entity.entity_id.slice(0, 8)}...</p>
        </div>
      )}
    </div>
  );
}
