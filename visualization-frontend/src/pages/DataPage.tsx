import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import type { Sample } from '@/types';

export const DataPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  const [samples, setSamples] = useState<Sample[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [parseProgress, setParseProgress] = useState<Record<string, number>>({});

  useEffect(() => {
    loadSamples();
  }, []);

  useEffect(() => {
    const interval = setInterval(loadSamples, 3000);
    return () => clearInterval(interval);
  }, []);

  const loadSamples = async () => {
    try {
      const data = await apiClient.getSamples();
      setSamples(data);
    } catch (err) {
      console.error('Failed to load samples:', err);
    }
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const sampleName = file.name.replace('.vcf.gz', '').replace('.vcf', '');

    try {
      setUploading(true);
      setUploadProgress(0);
      setUploadStatus('Creating sample record...');

      const sample = await apiClient.createSample({
        name: sampleName,
        species: 'Homo sapiens',
        assembly: 'hg38',
      });

      setUploadStatus('Uploading file...');
      
      await apiClient.uploadVCF(sample.id, file, (progress) => {
        setUploadProgress(progress);
      });

      setUploadStatus('File uploaded. Parsing in background...');
      setParseProgress((prev) => ({ ...prev, [sample.id]: 0 }));

      await loadSamples();

      setTimeout(() => {
        if (fileInputRef.current) {
          fileInputRef.current.value = '';
        }
      }, 1000);

    } catch (err) {
      setUploadStatus(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const deleteSample = async (sampleId: string) => {
    if (!confirm('Are you sure you want to delete this sample?')) return;
    try {
      await fetch(`/api/v1/samples/${sampleId}`, { method: 'DELETE' });
      loadSamples();
    } catch (err) {
      console.error('Failed to delete sample:', err);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'ready': return 'text-green-400';
      case 'parsing': return 'text-yellow-400';
      case 'failed': return 'text-red-400';
      default: return 'text-gray-400';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'ready': return '✓';
      case 'parsing': return '⏳';
      case 'failed': return '✕';
      default: return '○';
    }
  };

  return (
    <div className="min-h-screen bg-deep-space">
      <div className="max-w-6xl mx-auto p-6">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-white mb-2">Data Management</h1>
            <p className="text-gray-400">Upload and manage VCF files</p>
          </div>
          <Link to="/" className="text-gray-400 hover:text-white text-sm">
            ← Back to Home
          </Link>
        </div>

        <div className="card mb-8">
          <h2 className="text-lg font-semibold text-white mb-4">Upload VCF File</h2>
          
          <div className="border-2 border-dashed border-deep-sea rounded-xl p-8 text-center hover:border-cyber-teal transition-colors">
            <input
              ref={fileInputRef}
              type="file"
              accept=".vcf,.vcf.gz"
              onChange={handleFileSelect}
              disabled={uploading}
              className="hidden"
            />
            
            {uploading ? (
              <div>
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-molecule-orange mx-auto mb-4"></div>
                <p className="text-gray-300 mb-2">{uploadStatus}</p>
                <div className="w-64 mx-auto bg-deep-sea rounded-full h-2">
                  <div
                    className="bg-molecule-orange h-2 rounded-full transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  ></div>
                </div>
                <p className="text-xs text-gray-500 mt-2">{uploadProgress.toFixed(0)}%</p>
              </div>
            ) : (
              <div onClick={() => fileInputRef.current?.click()} className="cursor-pointer">
                <div className="text-5xl mb-4">📁</div>
                <p className="text-gray-300 mb-2">Click to select VCF file</p>
                <p className="text-xs text-gray-500">Supports .vcf and .vcf.gz files</p>
              </div>
            )}
          </div>

          <div className="mt-4 grid grid-cols-3 gap-4 text-sm">
            <div className="bg-deep-sea bg-opacity-30 rounded-lg p-3">
              <div className="text-cyber-teal font-mono text-lg">10GB</div>
              <div className="text-gray-500 text-xs">Max file size</div>
            </div>
            <div className="bg-deep-sea bg-opacity-30 rounded-lg p-3">
              <div className="text-molecule-orange font-mono text-lg">5M+</div>
              <div className="text-gray-500 text-xs">Variants supported</div>
            </div>
            <div className="bg-deep-sea bg-opacity-30 rounded-lg p-3">
              <div className="text-purple-400 font-mono text-lg">hg38</div>
              <div className="text-gray-500 text-xs">Reference assembly</div>
            </div>
          </div>
        </div>

        <div className="card">
          <h2 className="text-lg font-semibold text-white mb-4">
            Samples ({samples.length})
          </h2>

          {samples.length === 0 ? (
            <div className="text-center py-12">
              <div className="text-4xl mb-4">📂</div>
              <p className="text-gray-400">No samples uploaded yet</p>
            </div>
          ) : (
            <div className="space-y-3">
              {samples.map((sample) => (
                <div
                  key={sample.id}
                  className="flex items-center gap-4 p-4 bg-deep-sea bg-opacity-30 rounded-lg hover:bg-opacity-50 transition-colors"
                >
                  <div className={`text-xl ${getStatusColor(sample.status)}`}>
                    {getStatusIcon(sample.status)}
                  </div>
                  
                  <div className="flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-white">{sample.name}</span>
                      <span className="text-xs text-gray-500 bg-deep-space px-2 py-0.5 rounded">
                        {sample.assembly}
                      </span>
                    </div>
                    <div className="flex items-center gap-4 mt-1 text-xs text-gray-500">
                      <span>{sample.variantCount?.toLocaleString() || 0} variants</span>
                      <span>{new Date(sample.createdAt).toLocaleDateString()}</span>
                      <span className={getStatusColor(sample.status)} capitalize>
                        {sample.status}
                      </span>
                    </div>
                    {sample.status === 'parsing' && (
                      <div className="mt-2">
                        <div className="w-48 bg-deep-space rounded-full h-1.5">
                          <div
                            className="bg-yellow-400 h-1.5 rounded-full"
                            style={{ width: `${parseProgress[sample.id] || 0}%` }}
                          ></div>
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    {sample.status === 'ready' && (
                      <>
                        <button
                          onClick={() => navigate(`/browser/${sample.id}`)}
                          className="btn-secondary text-sm py-1"
                        >
                          View
                        </button>
                        <button
                          onClick={() => navigate('/browser/compare')}
                          className="btn-secondary text-sm py-1"
                        >
                          Compare
                        </button>
                      </>
                    )}
                    <button
                      onClick={() => deleteSample(sample.id)}
                      className="text-gray-400 hover:text-red-400 p-1"
                    >
                      🗑
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="mt-8 p-4 bg-deep-sea bg-opacity-20 rounded-lg text-xs text-gray-500">
          <p className="font-medium text-gray-400 mb-1">💡 Tips:</p>
          <ul className="list-disc list-inside space-y-1">
            <li>VEP or SnpEff annotated VCFs will have consequence information</li>
            <li>Files are parsed in the background - you can navigate away</li>
            <li>Use the browser to explore variants after parsing completes</li>
          </ul>
        </div>
      </div>
    </div>
  );
};
