'use client';

import { useState } from 'react';
import { Search, Clock, Calendar } from 'lucide-react';

interface HeaderProps {
  onSearch: (query: string) => void;
  asOf: Date | null;
  setAsOf: (date: Date | null) => void;
}

export default function Header({ onSearch, asOf, setAsOf }: HeaderProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [showTimeFilter, setShowTimeFilter] = useState(false);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    onSearch(searchQuery);
  };

  return (
    <header className="bg-card border-b border-border px-6 py-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <h1 className="text-xl font-semibold">Layer10 Memory System</h1>
          <span className="badge badge-primary">Visualization</span>
        </div>

        <div className="flex items-center gap-4">
          {/* Historical Filter */}
          <div className="relative">
            <button
              onClick={() => setShowTimeFilter(!showTimeFilter)}
              className={`flex items-center gap-2 px-3 py-2 rounded border border-border hover:bg-surface ${
                asOf ? 'text-primary' : 'text-muted'
              }`}
            >
              <Clock size={16} />
              <span className="text-sm">
                {asOf ? `As of ${asOf.toLocaleDateString()}` : 'Historical View'}
              </span>
            </button>

            {showTimeFilter && (
              <div className="absolute right-0 top-full mt-2 w-64 bg-card border border-border rounded-lg shadow-lg p-4 z-50">
                <label className="block text-sm font-medium mb-2">
                  Query as of specific date:
                </label>
                <input
                  type="datetime-local"
                  value={asOf ? asOf.toISOString().slice(0, 16) : ''}
                  onChange={(e) => setAsOf(e.target.value ? new Date(e.target.value) : null)}
                  className="w-full px-3 py-2 bg-surface border border-border rounded text-sm"
                />
                <button
                  onClick={() => {
                    setAsOf(null);
                    setShowTimeFilter(false);
                  }}
                  className="w-full mt-2 px-3 py-2 text-sm bg-primary hover:bg-primary-hover rounded"
                >
                  Clear Filter
                </button>
              </div>
            )}
          </div>

          {/* Search */}
          <form onSubmit={handleSearch} className="flex items-center gap-2">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted" size={16} />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search entities, claims..."
                className="pl-9 pr-4 py-2 w-64 bg-surface border border-border rounded text-sm focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-2 bg-primary hover:bg-primary-hover rounded text-sm font-medium"
            >
              Query
            </button>
          </form>
        </div>
      </div>
    </header>
  );
}
