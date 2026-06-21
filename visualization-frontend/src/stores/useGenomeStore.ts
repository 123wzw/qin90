import { create } from 'zustand';
import type { Variant, GenomeRange, Sample, Consequence, VariantType } from '@/types';

interface GenomeState {
  currentSample: Sample | null;
  samples: Sample[];
  selectedVariants: Variant[];
  currentRange: GenomeRange;
  zoomLevel: number;
  isLoading: boolean;
  error: string | null;
  
  filters: {
    variantTypes: VariantType[];
    consequences: Consequence[];
    minAf: number;
    genes: string[];
  };
  
  viewState: {
    width: number;
    height: number;
    isDragging: boolean;
    mousePosition: { x: number; y: number } | null;
  };

  hoveredVariant: Variant | null;
}

interface GenomeActions {
  setCurrentSample: (sample: Sample | null) => void;
  setSamples: (samples: Sample[]) => void;
  addSample: (sample: Sample) => void;
  setSelectedVariants: (variants: Variant[]) => void;
  toggleVariantSelection: (variant: Variant) => void;
  clearSelection: () => void;
  setCurrentRange: (range: GenomeRange) => void;
  setZoomLevel: (level: number) => void;
  setIsLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  setFilter: <K extends keyof GenomeState['filters']>(
    key: K,
    value: GenomeState['filters'][K]
  ) => void;
  resetFilters: () => void;
  setViewState: (state: Partial<GenomeState['viewState']>) => void;
  setHoveredVariant: (variant: Variant | null) => void;
}

export const useGenomeStore = create<GenomeState & GenomeActions>((set, get) => ({
  currentSample: null,
  samples: [],
  selectedVariants: [],
  currentRange: {
    chromosome: 'chr1',
    start: 0,
    end: 248956422,
  },
  zoomLevel: 0,
  isLoading: false,
  error: null,
  
  filters: {
    variantTypes: [],
    consequences: [],
    minAf: 0,
    genes: [],
  },
  
  viewState: {
    width: 1200,
    height: 600,
    isDragging: false,
    mousePosition: null,
  },

  hoveredVariant: null,

  setCurrentSample: (sample) => set({ currentSample: sample }),
  setSamples: (samples) => set({ samples }),
  addSample: (sample) => set((state) => ({ samples: [...state.samples, sample] })),
  
  setSelectedVariants: (variants) => set({ selectedVariants: variants }),
  toggleVariantSelection: (variant) => set((state) => {
    const isSelected = state.selectedVariants.some((v) => v.id === variant.id);
    if (isSelected) {
      return { selectedVariants: state.selectedVariants.filter((v) => v.id !== variant.id) };
    }
    return { selectedVariants: [...state.selectedVariants, variant] };
  }),
  clearSelection: () => set({ selectedVariants: [] }),
  
  setCurrentRange: (range) => set({ currentRange: range }),
  setZoomLevel: (level) => set({ zoomLevel: Math.max(0, Math.min(6, level)) }),
  setIsLoading: (loading) => set({ isLoading: loading }),
  setError: (error) => set({ error }),
  
  setFilter: (key, value) => set((state) => ({
    filters: { ...state.filters, [key]: value },
  })),
  resetFilters: () => set({
    filters: {
      variantTypes: [],
      consequences: [],
      minAf: 0,
      genes: [],
    },
  }),
  
  setViewState: (newState) => set((state) => ({
    viewState: { ...state.viewState, ...newState },
  })),
  
  setHoveredVariant: (variant) => set({ hoveredVariant: variant }),
}));
