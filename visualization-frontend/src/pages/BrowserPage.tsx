import React, { useEffect, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { GenomeBrowser } from '@/components/GenomeBrowser';
import { useGenomeStore } from '@/stores/useGenomeStore';
import { apiClient } from '@/api/client';
import type { Sample } from '@/types';

export const BrowserPage: React.FC = () => {
  const { sampleId } = useParams<{ sampleId: string }>();
  const navigate = useNavigate();
  
  const {
    currentSample,
    setCurrentSample,
    samples,
    setSamples,
    setViewState,
  } = useGenomeStore();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadSamples = async () => {
      try {
        setLoading(true);
        const data = await apiClient.getSamples();
        setSamples(data);
        
        if (sampleId) {
          const sample = data.find((s) => s.id === sampleId);
          if (sample) {
            setCurrentSample(sample);
          }
        } else if (data.length > 0) {
          setCurrentSample(data[0]);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load samples');
      } finally {
        setLoading(false);
      }
    };

    loadSamples();
  }, [sampleId, setSamples, setCurrentSample]);

  useEffect(() => {
    const updateDimensions = () => {
      setViewState({
        width: window.innerWidth,
        height: window.innerHeight,
      });
    };

    updateDimensions();
    window.addEventListener('resize', updateDimensions);
    return () => window.removeEventListener('resize', updateDimensions);
  }, [setViewState]);

  const handleSampleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newSampleId = e.target.value;
    const sample = samples.find((s) => s.id === newSampleId);
    if (sample) {
      setCurrentSample(sample);
      navigate(`/browser/${sample.id}`, { replace: true });
    }
  };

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
        <div className="text-center">
          <div className="text-red-400 text-lg mb-4">{error}</div>
          <Link to="/data" className="btn-primary">
            Upload VCF File
          </Link>
        </div>
      </div>
    );
  }

  if (samples.length === 0) {
    return (
      <div className="h-screen flex items-center justify-center bg-deep-space">
        <div className="text-center">
          <div className="text-6xl mb-4">🧬</div>
          <h2 className="text-xl text-gray-300 mb-2">No samples available</h2>
          <p className="text-gray-500 mb-6">Upload a VCF file to start exploring</p>
          <Link to="/data" className="btn-primary">
            Upload VCF File
          </Link>
        </div>
      </div>
    );
  }

  if (!currentSample) {
    return (
      <div className="h-screen flex items-center justify-center bg-deep-space">
        <div className="text-center">
          <h2 className="text-xl text-gray-300 mb-4">Select a sample to view</h2>
          <select
            onChange={(e) => {
              const sample = samples.find((s) => s.id === e.target.value);
              if (sample) setCurrentSample(sample);
            }}
            className="input-field"
          >
            <option value="">Select sample...</option>
            {samples.map((sample) => (
              <option key={sample.id} value={sample.id}>
                {sample.name}
              </option>
            ))}
          </select>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-deep-space">
      <div className="flex items-center gap-4 p-3 border-b border-deep-sea">
        <Link to="/" className="text-gray-400 hover:text-white text-sm">
          ← Back
        </Link>
        
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Sample:</label>
          <select
            value={currentSample.id}
            onChange={handleSampleChange}
            className="input-field text-sm"
          >
            {samples.map((sample) => (
              <option key={sample.id} value={sample.id}>
                {sample.name}
                {sample.status !== 'ready' && ` (${sample.status})`}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2 ml-4">
          <span className={`w-2 h-2 rounded-full ${
            currentSample.status === 'ready' ? 'bg-green-500' :
            currentSample.status === 'parsing' ? 'bg-yellow-500' :
            currentSample.status === 'failed' ? 'bg-red-500' : 'bg-gray-500'
          }`}></span>
          <span className="text-xs text-gray-400 capitalize">{currentSample.status}</span>
        </div>

        <div className="ml-auto flex items-center gap-3">
          <Link
            to="/browser/compare"
            className="btn-secondary text-sm py-1"
          >
            Compare Mode
          </Link>
          <Link
            to="/analysis"
            className="btn-secondary text-sm py-1"
          >
            Analysis
          </Link>
        </div>
      </div>

      <div className="flex-1 overflow-hidden">
        <GenomeBrowser sample={currentSample} />
      </div>
    </div>
  );
};
