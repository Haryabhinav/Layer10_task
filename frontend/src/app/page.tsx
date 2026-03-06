'use client';

import { useState } from 'react';
import Header from '@/components/Header';
import GraphView from '@/components/GraphView';
import Sidebar from '@/components/Sidebar';
import { Entity, Claim, Evidence, AmbiguousGroup } from '@/types';

export default function Home() {
  const [selectedEntity, setSelectedEntity] = useState<Entity | null>(null);
  const [selectedClaim, setSelectedClaim] = useState<Claim | null>(null);
  const [selectedEvidence, setSelectedEvidence] = useState<Evidence[]>([]);
  const [query, setQuery] = useState('');
  const [asOf, setAsOf] = useState<Date | null>(null);
  const [conflicts, setConflicts] = useState<any[]>([]);
  const [ambiguousGroups, setAmbiguousGroups] = useState<AmbiguousGroup[]>([]);

  const handleSearch = async (searchQuery: string) => {
    setQuery(searchQuery);
    // Will trigger graph update
  };

  return (
    <div className="h-screen flex flex-col">
      <Header onSearch={handleSearch} asOf={asOf} setAsOf={setAsOf} />

      <div className="flex flex-1 overflow-hidden">
        <Sidebar
          selectedEntity={selectedEntity}
          selectedClaim={selectedClaim}
          selectedEvidence={selectedEvidence}
          conflicts={conflicts}
          ambiguousGroups={ambiguousGroups}
          onCloseEntity={() => setSelectedEntity(null)}
          onCloseClaim={() => setSelectedClaim(null)}
        />

        <main className="flex-1">
          <GraphView
            query={query}
            asOf={asOf}
            onSelectEntity={setSelectedEntity}
            onSelectClaim={setSelectedClaim}
            onSelectEvidence={setSelectedEvidence}
            setConflicts={setConflicts}
            setAmbiguousGroups={setAmbiguousGroups}
          />
        </main>
      </div>
    </div>
  );
}
