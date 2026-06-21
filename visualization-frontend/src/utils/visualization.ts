import { VARIANT_COLORS, VARIANT_SHAPES } from '@/types';
import type { Variant, Consequence, VariantType } from '@/types';

export function getVariantColor(variant: Variant): string {
  return VARIANT_COLORS[variant.consequence];
}

export function getVariantColorFromConsequence(consequence: Consequence): string {
  return VARIANT_COLORS[consequence];
}

export function getVariantShape(variant: Variant): string {
  return VARIANT_SHAPES[variant.variantType];
}

export function getVariantShapeFromType(type: VariantType): string {
  return VARIANT_SHAPES[type];
}

export function getVariantRadius(variant: Variant, zoomLevel: number): number {
  const baseRadius = 3;
  const scaleFactor = 1 + zoomLevel * 0.3;
  
  if (variant.variantType === 'SV') {
    return baseRadius * 2 * scaleFactor;
  }
  if (variant.variantType === 'INDEL') {
    return baseRadius * 1.5 * scaleFactor;
  }
  
  return baseRadius * scaleFactor;
}

export function getVariantSize(variant: Variant, zoomLevel: number): number {
  return getVariantRadius(variant, zoomLevel) * 2;
}

export function scaleToViewport(
  value: number,
  min: number,
  max: number,
  viewportMin: number,
  viewportMax: number
): number {
  return viewportMin + ((value - min) / (max - min)) * (viewportMax - viewportMin);
}

export function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

export function generateVariantTooltip(variant: Variant): string {
  const lines: string[] = [];
  
  lines.push(`<strong>${variant.chromosome}:${variant.position.toLocaleString()}</strong>`);
  lines.push(`Type: ${variant.variantType}`);
  lines.push(`Consequence: ${variant.consequence}`);
  lines.push(`Ref/Alt: ${variant.ref} → ${variant.alt}`);
  lines.push(`Gene: ${variant.gene || 'Intergenic'}`);
  lines.push(`AF: ${(variant.af * 100).toFixed(2)}%`);
  lines.push(`Quality: ${variant.quality.toFixed(1)}`);
  
  if (variant.annotations) {
    if (variant.annotations.hgvsc) {
      lines.push(`HGVS c.: ${variant.annotations.hgvsc}`);
    }
    if (variant.annotations.hgvsp) {
      lines.push(`HGVS p.: ${variant.annotations.hgvsp}`);
    }
    if (variant.annotations.clinvar) {
      lines.push(`ClinVar: ${variant.annotations.clinvar}`);
    }
    if (variant.annotations.gnomadAF !== undefined) {
      lines.push(`gnomAD AF: ${(variant.annotations.gnomadAF * 100).toFixed(4)}%`);
    }
  }
  
  return lines.join('<br>');
}

export function generateHeatmapColor(value: number, min: number, max: number): string {
  const clampedValue = Math.max(min, Math.min(max, value));
  const normalized = (clampedValue - min) / (max - min);
  const clampedNormalized = Math.max(0, Math.min(1, normalized));
  const hue = (1 - clampedNormalized) * 240;
  return `hsl(${hue}, 80%, 50%)`;
}

export function generateBubbleColor(
  pValue: number,
  enrichmentFactor: number
): string {
  const logP = -Math.log10(pValue);
  const hue = Math.min(logP * 10, 240);
  const saturation = 60 + Math.min(enrichmentFactor * 5, 40);
  return `hsl(${hue}, ${saturation}%, 55%)`;
}

export function generateBubbleSize(geneCount: number, maxCount: number): number {
  const minSize = 5;
  const maxSize = 30;
  return minSize + (geneCount / maxCount) * (maxSize - minSize);
}

export function debounce<T extends (...args: unknown[]) => unknown>(
  func: T,
  wait: number
): (...args: Parameters<T>) => void {
  let timeout: NodeJS.Timeout | null = null;
  
  return (...args: Parameters<T>) => {
    if (timeout) {
      clearTimeout(timeout);
    }
    timeout = setTimeout(() => func(...args), wait);
  };
}

export function throttle<T extends (...args: unknown[]) => unknown>(
  func: T,
  limit: number
): (...args: Parameters<T>) => void {
  let inThrottle = false;
  
  return (...args: Parameters<T>) => {
    if (!inThrottle) {
      func(...args);
      inThrottle = true;
      setTimeout(() => {
        inThrottle = false;
      }, limit);
    }
  };
}
