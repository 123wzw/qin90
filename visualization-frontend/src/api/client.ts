import type {
  Variant,
  VariantQueryRequest,
  VariantQueryResponse,
  DensityPoint,
  Sample,
  ComparisonRequest,
  ComparisonVariant,
} from '@/types';
import type {
  LDAnalysisRequest,
  LDAnalysisResponse,
  PathwayEnrichmentRequest,
  PathwayEnrichmentResponse,
  PhenotypeAssociationRequest,
  PhenotypeAssociationResponse,
  AnalysisTask,
  HiCStructureRequest,
  HiCStructureResponse,
  VirtualSliceRequest,
  VirtualSliceResponse,
  HiCTimeSeriesRequest,
  HiCTimeSeriesResponse,
  HiCTADRequest,
  HiCTADResponse,
} from '@/types/analysis';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

class ApiClient {
  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    });

    if (!response.ok) {
      throw new Error(`API Error: ${response.status} ${response.statusText}`);
    }

    return response.json();
  }

  async queryVariants(request: VariantQueryRequest): Promise<VariantQueryResponse> {
    return this.request<VariantQueryResponse>('/variants/query', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getDensity(sampleId: string, chromosome: string, start: number, end: number): Promise<DensityPoint[]> {
    const params = new URLSearchParams({
      sample_id: sampleId,
      start: start.toString(),
      end: end.toString(),
      resolution: '1000',
    });
    return this.request<DensityPoint[]>(`/variants/density/${chromosome}?${params}`);
  }

  async getGenomeWideDensity(sampleId: string): Promise<Record<string, DensityPoint[]>> {
    return this.request<Record<string, DensityPoint[]>>(`/variants/density/genome/${sampleId}`);
  }

  async compareSamples(request: ComparisonRequest): Promise<ComparisonVariant[]> {
    return this.request<ComparisonVariant[]>('/variants/compare', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getSamples(): Promise<Sample[]> {
    return this.request<Sample[]>('/samples');
  }

  async getSample(sampleId: string): Promise<Sample> {
    return this.request<Sample>(`/samples/${sampleId}`);
  }

  async createSample(data: Partial<Sample>): Promise<Sample> {
    return this.request<Sample>('/samples', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async uploadVCF(sampleId: string, file: File, onProgress?: (progress: number) => void): Promise<Sample> {
    const formData = new FormData();
    formData.append('file', file);

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${API_BASE_URL}/samples/${sampleId}/upload`);
      
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && onProgress) {
          onProgress((e.loaded / e.total) * 100);
        }
      };

      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText));
        } else {
          reject(new Error(`Upload failed: ${xhr.status}`));
        }
      };

      xhr.onerror = () => reject(new Error('Upload failed'));
      xhr.send(formData);
    });
  }

  async submitLDAnalysis(request: LDAnalysisRequest): Promise<AnalysisTask> {
    return this.request<AnalysisTask>('/analysis/ld', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getLDAnalysisResult(taskId: string): Promise<LDAnalysisResponse> {
    return this.request<LDAnalysisResponse>(`/analysis/ld/${taskId}`);
  }

  async submitPathwayAnalysis(request: PathwayEnrichmentRequest): Promise<AnalysisTask> {
    return this.request<AnalysisTask>('/analysis/pathway', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getPathwayAnalysisResult(taskId: string): Promise<PathwayEnrichmentResponse> {
    return this.request<PathwayEnrichmentResponse>(`/analysis/pathway/${taskId}`);
  }

  async submitPhenotypeAnalysis(request: PhenotypeAssociationRequest): Promise<AnalysisTask> {
    return this.request<AnalysisTask>('/analysis/phenotype', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getPhenotypeAnalysisResult(taskId: string): Promise<PhenotypeAssociationResponse> {
    return this.request<PhenotypeAssociationResponse>(`/analysis/phenotype/${taskId}`);
  }

  async generateHiCStructure(request: HiCStructureRequest): Promise<HiCStructureResponse> {
    return this.request<HiCStructureResponse>('/hic/structure', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async computeVirtualSlice(request: VirtualSliceRequest): Promise<VirtualSliceResponse> {
    return this.request<VirtualSliceResponse>('/hic/virtual-slice', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async processHiCTimeSeries(request: HiCTimeSeriesRequest): Promise<HiCTimeSeriesResponse> {
    return this.request<HiCTimeSeriesResponse>('/hic/time-series', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async detectTADBoundaries(request: HiCTADRequest): Promise<HiCTADResponse> {
    return this.request<HiCTADResponse>('/hic/tad-boundaries', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getAnalysisTasks(sampleId?: string): Promise<AnalysisTask[]> {
    const params = sampleId ? `?sample_id=${sampleId}` : '';
    return this.request<AnalysisTask[]>(`/analysis/tasks${params}`);
  }

  createWebSocket(endpoint: string): WebSocket {
    const wsBaseUrl = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000/ws';
    return new WebSocket(`${wsBaseUrl}${endpoint}`);
  }
}

export const apiClient = new ApiClient();
