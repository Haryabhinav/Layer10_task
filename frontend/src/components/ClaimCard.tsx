'use client';

import { Claim } from '@/types';
import { AlertTriangle, CheckCircle } from 'lucide-react';

interface ClaimCardProps {
  claim: Claim;
  showFull?: boolean;
}

export default function ClaimCard({ claim, showFull = false }: ClaimCardProps) {
  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.9) return 'text-success';
    if (confidence >= 0.7) return 'text-warning';
    return 'text-error';
  };

  const getConfidenceIcon = (confidence: number) => {
    if (confidence >= 0.7) return <CheckCircle size={14} className="text-success" />;
    return <AlertTriangle size={14} className="text-warning" />;
  };

  return (
    <div className="card">
      <div className="flex items-start justify-between mb-2">
        <h4 className="font-semibold text-sm">{claim.attribute}</h4>
        <div className="flex items-center gap-1" title={`Confidence: ${(claim.confidence * 100).toFixed(0)}%`}>
          {getConfidenceIcon(claim.confidence)}
          <span className={`text-xs font-medium ${getConfidenceColor(claim.confidence)}`}>
            {(claim.confidence * 100).toFixed(0)}%
          </span>
        </div>
      </div>

      <div className="mb-2">
        <span className="text-muted text-xs">Value:</span>
        <p className="text-sm mt-1 font-medium">
          {typeof claim.value === 'object'
            ? JSON.stringify(claim.value, null, 2)
            : String(claim.value)}
        </p>
      </div>

      {showFull && (
        <div className="text-xs space-y-1 text-muted border-t border-border pt-2 mt-2">
          <div>Claim ID: {claim.claim_id.slice(0, 8)}...</div>
          <div>
            Valid: {new Date(claim.valid_from).toLocaleDateString()}
            {claim.valid_to && ` → ${new Date(claim.valid_to).toLocaleDateString()}`}
          </div>
        </div>
      )}
    </div>
  );
}
