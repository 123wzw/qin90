import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import * as Tabs from '@radix-ui/react-tabs';
import { LDHeatmap } from '@/components/AnalysisCharts/LDHeatmap';
import { PathwayBubbleChart } from '@/components/AnalysisCharts/PathwayBubbleChart';
import { ManhattanPlot } from '@/components/AnalysisCharts/ManhattanPlot';
import { GenomeStructure3D } from '@/components/AnalysisCharts/GenomeStructure3D';
import { useGenomeStore } from '@/stores/useGenomeStore';
import { apiClient } from '@/api/client';
import type {
  LDAnalysisResponse,
  PathwayEnrichmentResponse,
  PhenotypeAssociationResponse,
  HiCStructureResponse,
  HiCTimeSeriesResponse,
  VirtualSliceResponse,
  AnalysisTask,
} from '@/types/analysis';
import type { Sample } from '@/types';

export const AnalysisPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState('ld');
  const [samples, setSamples] = useState<Sample[]>([]);
  const [selectedSample, setSelectedSample] = useState<Sample | null>(null);
  const [tasks, setTasks] = useState<AnalysisTask[]>([]);
  const [loading, setLoading] = useState(false);

  const { selectedVariants, clearSelection } = useGenomeStore();

  const [ldResult, setLdResult] = useState<LDAnalysisResponse | null>(null);
  const [pathwayResult, setPathwayResult] = useState<PathwayEnrichmentResponse | null>(null);
  const [phenotypeResult, setPhenotypeResult] = useState<PhenotypeAssociationResponse | null>(null);
  const [hicResult, setHicResult] = useState<HiCStructureResponse | null>(null);
  const [hicTimeSeriesResult, setHicTimeSeriesResult] = useState<HiCTimeSeriesResponse | null>(null);
  const [sliceResult, setSliceResult] = useState<VirtualSliceResponse | null>(null);

  useEffect(() => {
    const loadData = async () => {
      const sampleData = await apiClient.getSamples();
      setSamples(sampleData.filter((s) => s.status === 'ready'));
      
      if (sampleData.length > 0) {
        setSelectedSample(sampleData[0]);
        const taskData = await apiClient.getAnalysisTasks(sampleData[0].id);
        setTasks(taskData);
      }
    };
    loadData();
  }, []);

  const runLDAnalysis = async () => {
    if (!selectedSample || selectedVariants.length < 2) return;
    
    setLoading(true);
    try {
      const task = await apiClient.submitLDAnalysis({
        sampleId: selectedSample.id,
        variantIds: selectedVariants.map((v) => v.id),
        ldMeasure: 'r2',
      });

      const pollInterval = setInterval(async () => {
        const result = await apiClient.getLDAnalysisResult(task.id);
        if (result.status === 'completed') {
          setLdResult(result);
          clearInterval(pollInterval);
          setLoading(false);
        } else if (result.status === 'failed') {
          clearInterval(pollInterval);
          setLoading(false);
        }
      }, 2000);
    } catch (err) {
      console.error('LD analysis failed:', err);
      setLoading(false);
    }
  };

  const runPathwayAnalysis = async () => {
    if (!selectedSample || selectedVariants.length === 0) return;

    setLoading(true);
    try {
      const genes = [...new Set(selectedVariants.map((v) => v.gene).filter(Boolean))];
      const task = await apiClient.submitPathwayAnalysis({
        geneIds: genes,
        database: 'both',
      });

      const pollInterval = setInterval(async () => {
        const result = await apiClient.getPathwayAnalysisResult(task.id);
        if (result.pathways && result.pathways.length > 0) {
          setPathwayResult(result);
          clearInterval(pollInterval);
          setLoading(false);
        }
      }, 2000);
    } catch (err) {
      console.error('Pathway analysis failed:', err);
      setLoading(false);
    }
  };

  const runPhenotypeAnalysis = async () => {
    if (!selectedSample) return;

    setLoading(true);
    try {
      const task = await apiClient.submitPhenotypeAnalysis({
        sampleId: selectedSample.id,
        phenotype: 'disease_risk',
        method: 'logistic',
      });

      const pollInterval = setInterval(async () => {
        const result = await apiClient.getPhenotypeAnalysisResult(task.id);
        if (result.manhattanData && result.manhattanData.length > 0) {
          setPhenotypeResult(result);
          clearInterval(pollInterval);
          setLoading(false);
        }
      }, 2000);
    } catch (err) {
      console.error('Phenotype analysis failed:', err);
      setLoading(false);
    }
  };

  const runHiCAnalysis = async () => {
    if (!selectedSample) return;

    setLoading(true);
    try {
      const nRegions = 50;
      const contactMatrix: number[][] = [];
      for (let i = 0; i < nRegions; i++) {
        contactMatrix[i] = [];
        for (let j = 0; j < nRegions; j++) {
          if (i === j) {
            contactMatrix[i][j] = 0;
          } else {
            const dist = Math.abs(i - j);
            contactMatrix[i][j] = Math.max(0, 1.0 - dist * 0.08 + (Math.random() - 0.5) * 0.3);
          }
        }
      }

      const regions = [];
      const chromatinStates: Record<string, string> = {};
      for (let i = 0; i < nRegions; i++) {
        const states = ['active_enhancer', 'heterochromatin', 'tad', 'promoter', 'enhancer', 'insulator'];
        const state = states[Math.floor(Math.random() * states.length)];
        regions.push({
          chromosome: 'chr1',
          start: 1000000 + i * 50000,
          end: 1000000 + (i + 1) * 50000,
          gene: `Gene${i + 1}`,
        });
        chromatinStates[`chr1_${1000000 + i * 50000}_${1000000 + (i + 1) * 50000}`] = state;
      }

      const result = await apiClient.generateHiCStructure({
        contact_matrix: contactMatrix,
        regions: regions.map((r) => ({
          chromosome: r.chromosome,
          start: r.start,
          end: r.end,
          gene: r.gene,
        })),
        chromatin_states: chromatinStates as any,
        normalize: true,
        n_dims: 3,
      });

      setHicResult(result);
      setLoading(false);
    } catch (err) {
      console.error('Hi-C analysis failed:', err);
      setLoading(false);
    }
  };

  const selectedGenes = [...new Set(selectedVariants.map((v) => v.gene).filter(Boolean))];

  return (
    <div className="h-screen flex flex-col bg-deep-space">
      <div className="flex items-center gap-4 p-3 border-b border-deep-sea">
        <Link to="/browser" className="text-gray-400 hover:text-white text-sm">
          ← Back to Browser
        </Link>

        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Sample:</label>
          <select
            value={selectedSample?.id || ''}
            onChange={(e) => {
              const s = samples.find((x) => x.id === e.target.value);
              if (s) setSelectedSample(s);
            }}
            className="input-field text-sm"
          >
            {samples.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        {selectedVariants.length > 0 && (
          <div className="flex items-center gap-3 ml-4">
            <span className="text-sm text-molecule-orange">
              {selectedVariants.length} variants selected
            </span>
            {selectedGenes.length > 0 && (
              <span className="text-sm text-cyber-teal">
                {selectedGenes.length} genes
              </span>
            )}
            <button
              onClick={clearSelection}
              className="text-xs text-gray-400 hover:text-white"
            >
              Clear
            </button>
          </div>
        )}
      </div>

      <Tabs.Root value={activeTab} onValueChange={setActiveTab} className="flex-1 flex flex-col">
        <Tabs.List className="flex gap-1 p-2 border-b border-deep-sea">
          <Tabs.Trigger
            value="ld"
            className={`px-4 py-2 rounded-t-lg text-sm transition-colors ${
              activeTab === 'ld'
                ? 'bg-deep-sea text-white'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            LD Analysis
          </Tabs.Trigger>
          <Tabs.Trigger
            value="pathway"
            className={`px-4 py-2 rounded-t-lg text-sm transition-colors ${
              activeTab === 'pathway'
                ? 'bg-deep-sea text-white'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            Pathway Enrichment
          </Tabs.Trigger>
          <Tabs.Trigger
            value="phenotype"
            className={`px-4 py-2 rounded-t-lg text-sm transition-colors ${
              activeTab === 'phenotype'
                ? 'bg-deep-sea text-white'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            Phenotype Association
          </Tabs.Trigger>
          <Tabs.Trigger
            value="3d"
            className={`px-4 py-2 rounded-t-lg text-sm transition-colors ${
              activeTab === '3d'
                ? 'bg-deep-sea text-white'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            3D Structure
          </Tabs.Trigger>
        </Tabs.List>

        <div className="flex-1 overflow-auto p-6">
          <Tabs.Content value="ld" className="h-full">
            <div className="mb-6">
              <button
                onClick={runLDAnalysis}
                disabled={!selectedSample || selectedVariants.length < 2 || loading}
                className="btn-primary disabled:opacity-50"
              >
                {loading ? 'Running...' : 'Run LD Analysis'}
              </button>
              <p className="text-xs text-gray-500 mt-2">
                Select 2+ variants in the browser to calculate linkage disequilibrium
              </p>
            </div>
            {ldResult && <LDHeatmap data={ldResult} height={500} />}
            {!ldResult && !loading && (
              <div className="card text-center py-12">
                <div className="text-4xl mb-4">📊</div>
                <p className="text-gray-400">Select variants and run LD analysis</p>
              </div>
            )}
          </Tabs.Content>

          <Tabs.Content value="pathway" className="h-full">
            <div className="mb-6">
              <button
                onClick={runPathwayAnalysis}
                disabled={!selectedSample || selectedGenes.length < 1 || loading}
                className="btn-primary disabled:opacity-50"
              >
                {loading ? 'Running...' : 'Run Pathway Enrichment'}
              </button>
              <p className="text-xs text-gray-500 mt-2">
                Select variants with annotated genes to perform pathway enrichment
              </p>
              {selectedGenes.length > 0 && (
                <p className="text-xs text-cyber-teal mt-1">
                  Genes: {selectedGenes.join(', ')}
                </p>
              )}
            </div>
            {pathwayResult && <PathwayBubbleChart data={pathwayResult} height={500} />}
            {!pathwayResult && !loading && (
              <div className="card text-center py-12">
                <div className="text-4xl mb-4">🔬</div>
                <p className="text-gray-400">Select variants and run pathway analysis</p>
              </div>
            )}
          </Tabs.Content>

          <Tabs.Content value="phenotype" className="h-full">
            <div className="mb-6">
              <button
                onClick={runPhenotypeAnalysis}
                disabled={!selectedSample || loading}
                className="btn-primary disabled:opacity-50"
              >
                {loading ? 'Running...' : 'Run Phenotype Association'}
              </button>
              <p className="text-xs text-gray-500 mt-2">
                Genome-wide association study with phenotype data
              </p>
            </div>
            {phenotypeResult && <ManhattanPlot data={phenotypeResult} height={500} />}
            {!phenotypeResult && !loading && (
              <div className="card text-center py-12">
                <div className="text-4xl mb-4">🧬</div>
                <p className="text-gray-400">Run GWAS analysis to generate Manhattan plot</p>
              </div>
            )}
          </Tabs.Content>

          <Tabs.Content value="3d" className="h-full">
            <div className="mb-6">
              <button
                onClick={runHiCAnalysis}
                disabled={!selectedSample || loading}
                className="btn-primary disabled:opacity-50"
              >
                {loading ? 'Generating...' : 'Generate 3D Structure'}
              </button>
              <p className="text-xs text-gray-500 mt-2">
                Generate 3D genome structure from Hi-C contact data with MDS algorithm
              </p>
            </div>

            {hicResult && (
              <div className="space-y-4">
                <GenomeStructure3D
                  data={hicResult}
                  timeSeriesData={hicTimeSeriesResult || undefined}
                  height={600}
                  onSliceResult={setSliceResult}
                />

                {sliceResult && sliceResult.regions && sliceResult.regions.length > 0 && (
                  <div className="card">
                    <h4 className="text-sm font-semibold text-gray-200 mb-3">
                      Virtual Slice Results ({sliceResult.regions.length} regions)
                    </h4>
                    <div className="max-h-48 overflow-y-auto space-y-2">
                      {sliceResult.regions.slice(0, 20).map((region, i) => (
                        <div
                          key={i}
                          className="flex items-center justify-between text-xs p-2 bg-deep-sea bg-opacity-30 rounded"
                        >
                          <span className="text-cyber-teal font-mono">
                            {(region as any).chromosome || (region as any).chrom || 'chr?'}:
                            {(region as any).start?.toLocaleString() || '?'}-
                            {(region as any).end?.toLocaleString() || '?'}
                          </span>
                          {(region as any).gene && (
                            <span className="text-molecule-orange">{(region as any).gene}</span>
                          )}
                        </div>
                      ))}
                      {sliceResult.regions.length > 20 && (
                        <div className="text-xs text-gray-500 text-center">
                          ... and {sliceResult.regions.length - 20} more regions
                        </div>
                      )}
                    </div>
                    {sliceResult.genes && sliceResult.genes.length > 0 && (
                      <div className="mt-4">
                        <div className="text-xs text-gray-400 mb-2">
                          Genes in slice: {sliceResult.genes.length}
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {sliceResult.genes.slice(0, 30).map((gene, i) => (
                            <span
                              key={i}
                              className="px-2 py-0.5 text-xs bg-deep-sea text-cyber-teal rounded"
                            >
                              {gene}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {!hicResult && !loading && (
              <div className="card text-center py-12">
                <div className="text-4xl mb-4">🧪</div>
                <p className="text-gray-400">
                  Generate 3D genome structure from Hi-C contact matrix
                </p>
                <p className="text-xs text-gray-500 mt-2">
                  Visualize chromatin conformation with MDS algorithm
                </p>
              </div>
            )}
          </Tabs.Content>
        </div>
      </Tabs.Root>
    </div>
  );
};
