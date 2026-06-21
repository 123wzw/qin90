import { CHROMOSOMES_HG38, ZOOM_LEVELS } from '@/types';
import type { GenomeRange, ZoomLevel } from '@/types';

export function getChromosomeSize(chromosome: string, assembly: string = 'hg38'): number {
  if (assembly === 'hg38') {
    const chr = CHROMOSOMES_HG38.find((c) => c.name === chromosome);
    return chr?.size || 0;
  }
  return 0;
}

export function getGenomeCoordinate(
  chromosome: string,
  position: number,
  assembly: string = 'hg38'
): number {
  if (assembly !== 'hg38') return position;
  
  let offset = 0;
  for (const chr of CHROMOSOMES_HG38) {
    if (chr.name === chromosome) {
      return offset + position;
    }
    offset += chr.size;
  }
  return position;
}

export function getChromosomeFromGenomeCoordinate(
  genomePosition: number,
  assembly: string = 'hg38'
): { chromosome: string; position: number } {
  if (assembly !== 'hg38') {
    return { chromosome: 'chr1', position: genomePosition };
  }
  
  let offset = 0;
  for (const chr of CHROMOSOMES_HG38) {
    if (genomePosition >= offset && genomePosition < offset + chr.size) {
      return { chromosome: chr.name, position: genomePosition - offset };
    }
    offset += chr.size;
  }
  
  return { chromosome: 'chr1', position: genomePosition };
}

export function getTotalGenomeSize(assembly: string = 'hg38'): number {
  if (assembly === 'hg38') {
    return CHROMOSOMES_HG38.reduce((sum, chr) => sum + chr.size, 0);
  }
  return 0;
}

export function calculateZoomLevel(
  rangeWidth: number,
  viewWidth: number
): ZoomLevel {
  const basesPerPixel = rangeWidth / viewWidth;
  
  for (let i = ZOOM_LEVELS.length - 1; i >= 0; i--) {
    if (basesPerPixel <= ZOOM_LEVELS[i].resolution * 10) {
      return ZOOM_LEVELS[i];
    }
  }
  
  return ZOOM_LEVELS[0];
}

export function formatPosition(position: number): string {
  if (position >= 1000000) {
    return `${(position / 1000000).toFixed(2)} Mb`;
  }
  if (position >= 1000) {
    return `${(position / 1000).toFixed(2)} kb`;
  }
  return `${position} bp`;
}

export function formatRange(start: number, end: number): string {
  return `${formatPosition(start)} - ${formatPosition(end)}`;
}

export function getVisibleRange(
  viewportX: number,
  viewportWidth: number,
  currentRange: GenomeRange,
  totalWidth: number
): GenomeRange {
  const rangeWidth = currentRange.end - currentRange.start;
  const start = currentRange.start + (viewportX / totalWidth) * rangeWidth;
  const end = start + (viewportWidth / totalWidth) * rangeWidth;
  
  return {
    chromosome: currentRange.chromosome,
    start: Math.max(0, Math.floor(start)),
    end: Math.ceil(end),
  };
}

export function zoomRange(
  currentRange: GenomeRange,
  factor: number,
  centerX: number,
  viewWidth: number
): GenomeRange {
  const rangeWidth = currentRange.end - currentRange.start;
  const centerPosition = currentRange.start + (centerX / viewWidth) * rangeWidth;
  const newWidth = rangeWidth / factor;
  
  const chrSize = getChromosomeSize(currentRange.chromosome);
  const newStart = Math.max(0, centerPosition - newWidth / 2);
  const newEnd = Math.min(chrSize, centerPosition + newWidth / 2);
  
  return {
    chromosome: currentRange.chromosome,
    start: Math.floor(newStart),
    end: Math.ceil(newEnd),
  };
}

export function panRange(
  currentRange: GenomeRange,
  deltaX: number,
  viewWidth: number
): GenomeRange {
  const rangeWidth = currentRange.end - currentRange.start;
  const deltaPosition = (deltaX / viewWidth) * rangeWidth;
  
  const chrSize = getChromosomeSize(currentRange.chromosome);
  let newStart = currentRange.start - deltaPosition;
  let newEnd = currentRange.end - deltaPosition;
  
  if (newStart < 0) {
    newStart = 0;
    newEnd = rangeWidth;
  }
  if (newEnd > chrSize) {
    newEnd = chrSize;
    newStart = chrSize - rangeWidth;
  }
  
  return {
    chromosome: currentRange.chromosome,
    start: Math.floor(newStart),
    end: Math.ceil(newEnd),
  };
}

export function getCentromerePosition(chromosome: string): number {
  const centromeres: Record<string, number> = {
    chr1: 125000000,
    chr2: 93300000,
    chr3: 91000000,
    chr4: 50400000,
    chr5: 48400000,
    chr6: 61000000,
    chr7: 59900000,
    chr8: 45600000,
    chr9: 49000000,
    chr10: 40200000,
    chr11: 53700000,
    chr12: 35800000,
    chr13: 17900000,
    chr14: 17600000,
    chr15: 19000000,
    chr16: 36800000,
    chr17: 24000000,
    chr18: 17200000,
    chr19: 26500000,
    chr20: 27500000,
    chr21: 13200000,
    chr22: 14700000,
    chrX: 58600000,
    chrY: 10400000,
  };
  
  return centromeres[chromosome] || 0;
}

export function generateCytogeneticBands(chromosome: string): Array<{
  start: number;
  end: number;
  stain: 'gneg' | 'gpos25' | 'gpos50' | 'gpos75' | 'gpos100' | 'acen' | 'stalk' | 'gvar';
  name: string;
}> {
  const size = getChromosomeSize(chromosome);
  const centromere = getCentromerePosition(chromosome);
  const bands = [];
  
  const bandCount = Math.max(10, Math.floor(size / 10000000));
  const bandSize = size / bandCount;
  
  for (let i = 0; i < bandCount; i++) {
    const start = Math.floor(i * bandSize);
    const end = Math.floor((i + 1) * bandSize);
    const mid = (start + end) / 2;
    
    let stain: typeof bands[0]['stain'];
    if (mid > centromere - bandSize && mid < centromere + bandSize) {
      stain = 'acen';
    } else if (i % 2 === 0) {
      stain = Math.random() > 0.5 ? 'gpos50' : 'gpos75';
    } else {
      stain = 'gneg';
    }
    
    const arm = mid < centromere ? 'p' : 'q';
    const bandNumber = arm === 'p' 
      ? Math.floor((centromere - mid) / bandSize) + 1
      : Math.floor((mid - centromere) / bandSize) + 1;
    
    bands.push({
      start,
      end,
      stain,
      name: `${chromosome}${arm}${bandNumber}`,
    });
  }
  
  return bands;
}
