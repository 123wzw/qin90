import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ComparisonView } from '@/components/ComparisonView';
import { useComparisonStore } from '@/stores/useComparisonStore';
import { apiClient } from '@/api/client';
import type { Sample } from '@/types';

export const ComparisonPage: React.FC = () => {
  const navigate = useNavigate();
  
  const {
    sample1,
    sample2,
    setSample1,
    setSample2,
    swapSamples,
  } = useComparisonStore();

  const [samples, setSamples] = useState<Sample[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadSamples = async () => {
      try {
        const data = await apiClient.getSamples();
        setSamples(data.filter((s) => s.status === 'ready'));
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load samples');
      } finally {
        setLoading(false);
      }
    };

    loadSamples();
  }, []);

  const readySamples = samples.filter((s) => s.status === 'ready');

  if (loading) {
    return (
      <div className="h-screen flex items-center justify-center bg-deep-space">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-molecule-orange"></div>
        <span className="ml-3 text-gray-400">Loading samples...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-screen flex items-center justify-center bg-deep-space">
        <div className="text-red-400">{error}</div>
      </div>
    );
  }

  if (readySamples.length < 2) {
    return (
      <div className="h-screen flex items-center justify-center bg-deep-space">
        <div className="text-center">
          <div className="text-6xl mb-4">🔬</div>
          <h2 className="text-xl text-gray-300 mb-2">Need at least 2 samples</h2>
          <p className="text-gray-500 mb-6">Upload two VCF files to compare</p>
          <Link to="/data" className="btn-primary">
            Upload VCF Files
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-deep-space">
      <div className="flex items-center gap-4 p-3 border-b border-deep-sea">
        <Link to="/browser" className="text-gray-400 hover:text-white text-sm">
          ← Back to Browser
        </Link>

        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Sample 1:</label>
          <select
            value={sample1?.id || ''}
            onChange={(e) => {
              const s = samples.find((x) => x.id === e.target.value);
              if (s) setSample1(s);
            }}
            className="input-field text-sm"
          >
            <option value="">Select sample...</option>
            {readySamples.map((s) => (
              <option key={s.id} value={s.id} disabled={s.id === sample2?.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        <button
          onClick={swapSamples}
          disabled={!sample1 || !sample2}
          className="btn-secondary px-3 py-1 text-sm disabled:opacity-50"
        >
          ⇄
        </button>

        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Sample 2:</label>
          <select
            value={sample2?.id || ''}
            onChange={(e) => {
              const s = samples.find((x) => x.id === e.target.value);
              if (s) setSample2(s);
            }}
            className="input-field text-sm"
          >
            <option value="">Select sample...</option>
            {readySamples.map((s) => (
              <option key={s.id} value={s.id} disabled={s.id === sample1?.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        <div className="ml-auto">
          <Link
            to="/analysis"
            className="btn-secondary text-sm py-1"
          >
            Analysis Tools
          </Link>
        </div>
      </div>

      <div className="flex-1 overflow-hidden">
        {sample1 && sample2 ? (
          <ComparisonView sample1={sample1} sample2={sample2} />
        ) : (
          <div className="h-full flex items-center justify-center">
            <div className="text-center">
              <div className="text-4xl mb-4">👆</div>
              <p className="text-gray-400">Select two samples to compare</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
