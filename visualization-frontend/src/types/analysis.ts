export interface LDAnalysisRequest {
  sampleId: string;
  variantIds: string[];
  windowSize?: number;
  ldMeasure: 'r2' | 'd';
}

export interface LDAnalysisResponse {
  taskId: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  matrix: number[][];
  variantIds: string[];
  positions: number[];
  chromosomes: string[];
}

export interface PathwayEnrichmentRequest {
  geneIds: string[];
  database: 'KEGG' | 'Reactome' | 'both';
  background?: string[];
  pValueCutoff?: number;
}

export interface PathwayResult {
  id: string;
  name: string;
  database: 'KEGG' | 'Reactome';
  geneCount: number;
  geneRatio: number;
  bgRatio: number;
  pValue: number;
  adjustedPValue: number;
  enrichmentFactor: number;
  genes: string[];
}

export interface PathwayEnrichmentResponse {
  pathways: PathwayResult[];
  totalPathways: number;
  significantCount: number;
}

export interface PhenotypeAssociationRequest {
  sampleId: string;
  phenotype: string;
  covariates?: string[];
  method: 'chi-square' | 'logistic' | 'linear';
  chromosome?: string;
}

export interface GWASResult {
  variantId: string;
  chromosome: string;
  position: number;
  pValue: number;
  logPValue: number;
  effectSize?: number;
  standardError?: number;
  gene?: string;
  consequence?: string;
}

export interface PhenotypeAssociationResponse {
  results: GWASResult[];
  totalVariants: number;
  significantCount: number;
  lambdaGC: number;
  manhattanData: Array<{
    chromosome: string;
    position: number;
    logPValue: number;
    isSignificant: boolean;
  }>;
}

export interface AnalysisTask {
  id: string;
  type: 'ld' | 'pathway' | 'phenotype' | 'hic';
  status: 'pending' | 'running' | 'completed' | 'failed';
  sampleId: string;
  parameters: Record<string, unknown>;
  result?: Record<string, unknown>;
  errorMessage?: string;
  createdAt: string;
  completedAt?: string;
}

export type ChromatinState =
  | 'active_enhancer'
  | 'heterochromatin'
  | 'tad'
  | 'promoter'
  | 'enhancer'
  | 'insulator';

export interface RegionInfo {
  chromosome: string;
  start: number;
  end: number;
  gene?: string;
}

export interface HiCNode {
  id: number;
  position?: number[];
  x?: number;
  y?: number;
  z?: number;
  chromatin_state?: string;
  color?: string;
  region?: RegionInfo;
  chrom?: string;
  start?: number;
  end?: number;
  name?: string;
  genes?: string[];
  variants?: unknown[];
}

export interface HiCEdge {
  source: number;
  target: number;
  weight: number;
  distance?: number;
}

export interface HiCStructureRequest {
  contact_matrix: number[][];
  regions: RegionInfo[];
  chromatin_states?: Record<string, ChromatinState>;
  normalize?: boolean;
  n_dims?: number;
}

export interface HiCStructureResponse {
  nodes: HiCNode[];
  edges: HiCEdge[];
  tad_boundaries: number[];
  metadata: Record<string, unknown>;
}

export interface VirtualSliceRequest {
  structure: HiCStructureResponse;
  plane_normal: number[];
  plane_offset: number;
  thickness?: number;
}

export interface VirtualSliceResponse {
  regions: RegionInfo[];
  genes: string[];
  variants: unknown[];
  slice_coordinates: number[][];
}

export interface HiCTimeSeriesRequest {
  matrices: number[][][];
  regions: RegionInfo[];
  n_timepoints: number;
}

export interface HiCTimeSeriesResponse {
  timepoints: Array<{
    timepoint: number;
    nodes: HiCNode[];
    edges: HiCEdge[];
  }>;
  interpolation_steps: number;
}

export interface HiCTADRequest {
  contact_matrix: number[][];
  window_size?: number;
}

export interface HiCTADResponse {
  boundaries: number[];
  tad_regions: Array<{
    start_idx: number;
    end_idx: number;
  }>;
}

export const CHROMATIN_COLORS: Record<string, string> = {
  active_enhancer: '#E74C3C',
  heterochromatin: '#3498DB',
  tad: '#2ECC71',
  promoter: '#F39C12',
  enhancer: '#E67E22',
  insulator: '#9B59B6',
  default: '#9CA3AF',
};
