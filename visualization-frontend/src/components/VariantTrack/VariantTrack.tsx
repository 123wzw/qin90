import React, { useState, useMemo, useCallback } from 'react';
import { DeckGL } from '@deck.gl/react';
import { OrthographicView } from '@deck.gl/core';
import type { Layer } from '@deck.gl/core';
import { VariantLayer, createVariantLayers, VariantData } from '@/layers/VariantLayer';
import { DensityHeatmapLayer, convertToDensityData, DensityData } from '@/layers/DensityHeatmapLayer';
import { useGenomeStore } from '@/stores/useGenomeStore';
import { getVariantColor, generateVariantTooltip, scaleToViewport } from '@/utils/visualization';
import { calculateZoomLevel } from '@/utils/genome';
import type { Variant, DensityPoint, GenomeRange } from '@/types';

interface VariantTrackProps {
  variants: Variant[];
  densityData?: DensityPoint[];
  currentRange: GenomeRange;
  width: number;
  height: number;
  onVariantHover?: (variant: Variant | null, x?: number, y?: number) => void;
  onVariantClick?: (variant: Variant) => void;
}

export const VariantTrack: React.FC<VariantTrackProps> = ({
  variants,
  densityData,
  currentRange,
  width,
  height,
  onVariantHover,
  onVariantClick,
}) => {
  const {
    zoomLevel,
    filters,
    toggleVariantSelection,
    selectedVariants,
    setHoveredVariant,
  } = useGenomeStore();

  const [tooltip, setTooltip] = useState<{
    x: number;
    y: number;
    content: string;
  } | null>(null);

  const trackY = height / 2;
  const rangeWidth = currentRange.end - currentRange.start;

  const currentZoomLevel = useMemo(() => {
    return calculateZoomLevel(rangeWidth, width).level;
  }, [rangeWidth, width]);

  const filteredVariants = useMemo(() => {
    return variants.filter((variant) => {
      if (filters.variantTypes.length > 0 && !filters.variantTypes.includes(variant.variantType)) {
        return false;
      }
      if (filters.consequences.length > 0 && !filters.consequences.includes(variant.consequence)) {
        return false;
      }
      if (variant.af < filters.minAf) {
        return false;
      }
      if (filters.genes.length > 0 && !filters.genes.includes(variant.gene)) {
        return false;
      }
      return true;
    });
  }, [variants, filters]);

  const variantLayerData = useMemo<VariantData[]>(() => {
    return filteredVariants.map((variant) => ({
      ...variant,
      position: [
        scaleToViewport(variant.position, currentRange.start, currentRange.end, 0, width),
        trackY + (Math.random() - 0.5) * 30,
      ],
    }));
  }, [filteredVariants, currentRange, width, trackY]);

  const densityLayerData = useMemo<DensityData[]>(() => {
    if (!densityData) return [];
    return convertToDensityData(densityData, trackY, 0);
  }, [densityData, trackY]);

  const snpData = variantLayerData.filter((d) => d.variantType === 'SNP');
  const indelData = variantLayerData.filter((d) => d.variantType === 'INDEL');
  const svData = variantLayerData.filter((d) => d.variantType === 'SV');

  const handleHover = useCallback(
    (info: { object: VariantData | null; x: number; y: number }) => {
      if (info.object) {
        setTooltip({
          x: info.x,
          y: info.y,
          content: generateVariantTooltip(info.object),
        });
        setHoveredVariant(info.object);
        onVariantHover?.(info.object, info.x, info.y);
      } else {
        setTooltip(null);
        setHoveredVariant(null);
        onVariantHover?.(null);
      }
    },
    [setHoveredVariant, onVariantHover]
  );

  const handleClick = useCallback(
    (info: { object: VariantData | null; x: number; y: number }) => {
      if (info.object) {
        toggleVariantSelection(info.object);
        onVariantClick?.(info.object);
      }
    },
    [toggleVariantSelection, onVariantClick]
  );

  const layers = useMemo<Layer[]>(() => {
    const result: Layer[] = [];

    if (densityLayerData.length > 0 && currentZoomLevel <= 2) {
      result.push(
        new DensityHeatmapLayer({
          id: 'track-density',
          data: densityLayerData,
          radiusPixels: 15,
          intensity: 0.8,
        })
      );
    }

    if (currentZoomLevel >= 2) {
      const variantLayers = createVariantLayers(
        snpData,
        indelData,
        svData,
        currentZoomLevel,
        handleHover,
        handleClick
      );
      result.push(...variantLayers);
    }

    if (selectedVariants.length > 0) {
      const selectedData: VariantData[] = selectedVariants.map((variant) => ({
        ...variant,
        position: [
          scaleToViewport(variant.position, currentRange.start, currentRange.end, 0, width),
          trackY,
        ],
      }));

      result.push(
        new VariantLayer({
          id: 'selected-variants',
          data: selectedData,
          zoomLevel: currentZoomLevel,
          getFillColor: [255, 255, 255, 255],
          getRadius: (d) => 8,
          lineWidthMinPixels: 3,
          getLineColor: [255, 107, 53, 255],
        })
      );
    }

    return result;
  }, [
    densityLayerData,
    snpData,
    indelData,
    svData,
    currentZoomLevel,
    selectedVariants,
    currentRange,
    width,
    trackY,
    handleHover,
    handleClick,
  ]);

  const viewState = useMemo(
    () => ({
      target: [width / 2, height / 2, 0],
      zoom: 0,
      minZoom: -10,
      maxZoom: 10,
    }),
    [width, height]
  );

  const view = useMemo(
    () =>
      new OrthographicView({
        id: 'variant-track-view',
        controller: false,
        height,
        width,
      }),
    [width, height]
  );

  return (
    <div className="relative" style={{ width, height }}>
      <div className="absolute left-0 top-0 h-full flex items-center px-2 text-xs text-gray-400 border-r border-deep-sea">
        Variants
      </div>
      
      <div className="absolute left-16 right-0 top-0 bottom-0">
        <DeckGL
          views={view}
          viewState={viewState}
          layers={layers}
          width={width - 64}
          height={height}
          style={{ position: 'absolute', left: 0, top: 0 }}
        />
      </div>

      <div className="absolute left-16 right-0 top-0 h-6 flex items-center px-2 text-xs text-gray-500 border-b border-deep-sea">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-full bg-synonymous"></span>
            <span>Synonymous</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-full bg-missense"></span>
            <span>Missense</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-full bg-nonsense"></span>
            <span>Nonsense</span>
          </div>
          <div className="flex items-center gap-1">
            <span className="w-3 h-3 rounded-full bg-splice"></span>
            <span>Splice</span>
          </div>
        </div>
      </div>

      {tooltip && (
        <div
          className="absolute z-50 px-3 py-2 bg-deep-space border border-deep-sea rounded-lg text-xs text-gray-100 pointer-events-none shadow-xl max-w-xs"
          style={{
            left: tooltip.x + 16,
            top: tooltip.y - 10,
            transform: 'translateY(-50%)',
          }}
          dangerouslySetInnerHTML={{ __html: tooltip.content }}
        />
      )}
    </div>
  );
};
