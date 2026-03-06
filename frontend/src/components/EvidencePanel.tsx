'use client';

import { Evidence } from '@/types';
import { FileText, ExternalLink } from 'lucide-react';

interface EvidencePanelProps {
  evidence: Evidence[];
}

export default function EvidencePanel({ evidence }: EvidencePanelProps) {
  if (evidence.length === 0) {
    return (
      <div className="text-center py-4">
        <FileText className="mx-auto mb-2 text-muted" size={24} />
        <p className="text-muted text-sm">No evidence available</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {evidence.map((ev, idx) => (
        <div key={idx} className="evidence-quote">
          <div className="flex items-start gap-2 mb-1">
            <FileText size={14} className="text-primary mt-0.5 flex-shrink-0" />
            <span className="text-xs text-muted font-mono">
              {ev.source_id}
            </span>
            {ev.char_start !== undefined && ev.char_end !== undefined && (
              <span className="text-xs text-muted ml-auto">
                chars {ev.char_start}-{ev.char_end}
              </span>
            )}
          </div>
          <p className="text-sm italic">"{ev.excerpt}"</p>
        </div>
      ))}
    </div>
  );
}
