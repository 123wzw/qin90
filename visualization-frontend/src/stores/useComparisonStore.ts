import { create } from 'zustand';
import type { Sample, ComparisonVariant, GenomeRange } from '@/types';

interface ComparisonState {
  sample1: Sample | null;
  sample2: Sample | null;
  currentRange: GenomeRange;
  comparisonVariants: ComparisonVariant[];
  showConnections: boolean;
  highlightSomaticOnly: boolean;
  isLoading: boolean;
  selectedVariants: string[];
}

interface ComparisonActions {
  setSample1: (sample: Sample | null) => void;
  setSample2: (sample: Sample | null) => void;
  swapSamples: () => void;
  setCurrentRange: (range: GenomeRange) => void;
  setComparisonVariants: (variants: ComparisonVariant[]) => void;
  setShowConnections: (show: boolean) => void;
  setHighlightSomaticOnly: (highlight: boolean) => void;
  setIsLoading: (loading: boolean) => void;
  toggleVariantSelection: (variantKey: string) => void;
  clearSelection: () => void;
  reset: () => void;
}

export const useComparisonStore = create<ComparisonState & ComparisonActions>((set, get) => ({
  sample1: null,
  sample2: null,
  currentRange: {
    chromosome: 'chr1',
    start: 0,
    end: 248956422,
  },
  comparisonVariants: [],
  showConnections: true,
  highlightSomaticOnly: false,
  isLoading: false,
  selectedVariants: [],

  setSample1: (sample) => set({ sample1: sample }),
  setSample2: (sample) => set({ sample2: sample }),
  swapSamples: () => set((state) => ({
    sample1: state.sample2,
    sample2: state.sample1,
  })),
  setCurrentRange: (range) => set({ currentRange: range }),
  setComparisonVariants: (variants) => set({ comparisonVariants: variants }),
  setShowConnections: (show) => set({ showConnections: show }),
  setHighlightSomaticOnly: (highlight) => set({ highlightSomaticOnly: highlight }),
  setIsLoading: (loading) => set({ isLoading: loading }),
  toggleVariantSelection: (variantKey) => set((state) => {
    const isSelected = state.selectedVariants.includes(variantKey);
    if (isSelected) {
      return { selectedVariants: state.selectedVariants.filter((k) => k !== variantKey) };
    }
    return { selectedVariants: [...state.selectedVariants, variantKey] };
  }),
  clearSelection: () => set({ selectedVariants: [] }),
  reset: () => set({
    sample1: null,
    sample2: null,
    comparisonVariants: [],
    selectedVariants: [],
  }),
}));
