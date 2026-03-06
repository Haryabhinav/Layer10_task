export interface Entity {
  entity_id: string;
  name: string;
  entity_type: 'Person' | 'Component' | 'Concept';
  attributes?: Record<string, any>;
}

export interface Claim {
  record_id: string;
  claim_id: string;
  entity_id: string;
  attribute: string;
  value: any;
  confidence: number;
  statement?: string;
  valid_from: string;
  valid_to?: string;
}

export interface Evidence {
  claim_id: string;
  excerpt: string;
  char_start: number;
  char_end: number;
  source_id: string;
}

export interface Conflict {
  entity_id: string;
  attribute: string;
  conflicting_values: any[];
  claim_count: number;
}

export interface AmbiguousValue {
  value: any;
  claim_ids: string[];
  confidence: number;
  supporting_claims: number;
  statement: string;
}

export interface AmbiguousGroup {
  entity_id: string;
  attribute: string;
  options: AmbiguousValue[];
}

export interface ContextPack {
  entities: Entity[];
  claims: Claim[];
  evidence: Evidence[];
  conflicts: Conflict[];
  ambiguous_groups: AmbiguousGroup[];
  provenance: string[];
}

export interface MergeRecord {
  merge_id: string;
  source_entity_id: string;
  target_entity_id: string;
  merge_reason: string;
  merge_score: number;
  system_from: string;
  reversed_by?: string;
}

export interface EntityDetail extends Entity {
  claims: Claim[];
  aliases?: string[];
  merge_history?: MergeRecord[];
}
