export type VariantType = 'SNP' | 'INDEL' | 'SV';
export type Consequence = 'synonymous' | 'missense' | 'nonsense' | 'splice';

export interface Variant {
  id: string;
  chromosome: string;
  position: number;
  ref: string;
  alt: string;
  variantType: VariantType;
  consequence: Consequence;
  gene: string;
  af: number;
  quality: number;
  filter: string;
  annotations?: VariantAnnotation;
}

export interface VariantAnnotation {
  hgvsc?: string;
  hgvsp?: string;
  clinvar?: string;
  gnomadAF?: number;
  sift?: number;
  polyphen?: number;
}

export interface VariantQueryRequest {
  sampleId: string;
  chromosome: string;
  start: number;
  end: number;
  filters?: {
    variantTypes?: VariantType[];
    consequences?: Consequence[];
    minAf?: number;
    genes?: string[];
  };
  limit?: number;
}

export interface VariantQueryResponse {
  variants: Variant[];
  total: number;
  queryTime: number;
}

export interface DensityPoint {
  position: number;
  count: number;
}

export interface Sample {
  id: string;
  name: string;
  species: string;
  assembly: string;
  variantCount: number;
  status: 'uploading' | 'parsing' | 'ready' | 'failed';
  createdAt: string;
  metadata?: Record<string, unknown>;
}

export interface ComparisonVariant {
  position: number;
  chromosome: string;
  ref: string;
  alt: string;
  sample1Variant?: Variant;
  sample2Variant?: Variant;
  isShared: boolean;
  isSomatic: boolean;
}

export interface ComparisonRequest {
  sample1Id: string;
  sample2Id: string;
  chromosome: string;
  start: number;
  end: number;
}

export interface GenomeRange {
  chromosome: string;
  start: number;
  end: number;
}

export interface ZoomLevel {
  level: number;
  resolution: number;
  description: string;
}

export const VARIANT_COLORS: Record<Consequence, string> = {
  synonymous: '#2ECC71',
  missense: '#FFB800',
  nonsense: '#E74C3C',
  splice: '#9B59B6',
};

export const VARIANT_SHAPES: Record<VariantType, string> = {
  SNP: 'circle',
  INDEL: 'triangle',
  SV: 'rectangle',
};

export const CHROMOSOMES_HG38: Array<{ name: string; size: number }> = [
  { name: 'chr1', size: 248956422 },
  { name: 'chr2', size: 242193529 },
  { name: 'chr3', size: 198295559 },
  { name: 'chr4', size: 190214555 },
  { name: 'chr5', size: 181538259 },
  { name: 'chr6', size: 170805979 },
  { name: 'chr7', size: 159345973 },
  { name: 'chr8', size: 145138636 },
  { name: 'chr9', size: 138394717 },
  { name: 'chr10', size: 133797422 },
  { name: 'chr11', size: 135086622 },
  { name: 'chr12', size: 133275309 },
  { name: 'chr13', size: 114364328 },
  { name: 'chr14', size: 107043718 },
  { name: 'chr15', size: 101991189 },
  { name: 'chr16', size: 90338345 },
  { name: 'chr17', size: 83257441 },
  { name: 'chr18', size: 80373285 },
  { name: 'chr19', size: 58617616 },
  { name: 'chr20', size: 64444167 },
  { name: 'chr21', size: 46709983 },
  { name: 'chr22', size: 50818468 },
  { name: 'chrX', size: 156040895 },
  { name: 'chrY', size: 57227415 },
];

export const ZOOM_LEVELS: ZoomLevel[] = [
  { level: 0, resolution: 3000000, description: 'Genome-wide' },
  { level: 1, resolution: 1000000, description: 'Chromosome arm' },
  { level: 2, resolution: 100000, description: 'Large region' },
  { level: 3, resolution: 10000, description: 'Gene region' },
  { level: 4, resolution: 1000, description: 'Exon region' },
  { level: 5, resolution: 100, description: 'Base-pair region' },
  { level: 6, resolution: 1, description: 'Single base' },
];
