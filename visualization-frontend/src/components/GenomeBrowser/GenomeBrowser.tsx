import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { Ideogram } from '@/components/Ideogram';
import { VariantTrack } from '@/components/VariantTrack';
import { useGenomeStore } from '@/stores/useGenomeStore';
import { apiClient } from '@/api/client';
import { scaleToViewport, formatRange, formatPosition } from '@/utils/genome';
import { CHROMOSOMES_HG38 } from '@/types';
import type { GenomeRange, Sample, Variant } from '@/types';

interface GenomeBrowserProps {
  sample: Sample;
}

export const GenomeBrowser: React.FC<GenomeBrowserProps> = ({ sample }) => {
  const {
    currentRange,
    setCurrentRange,
    zoomLevel,
    setZoomLevel,
    isLoading,
    setIsLoading,
    setError,
    selectedVariants,
    clearSelection,
    filters,
    viewState,
    setViewState,
  } = useGenomeStore();

  const [variants, setVariants] = useState<Variant[]>([]);
  const [densityData, setDensityData] = useState<Array<{ position: number; count: number }>>([]);
  const containerRef = useRef<HTMLDivElement>(null);

  const browserWidth = viewState.width;
  const ideogramHeight = 60;
  const trackHeight = 200;
  const axisHeight = 40;

  const loadVariants = useCallback(async () => {
    if (!sample) return;

    setIsLoading(true);
    setError(null);

    try {
      const rangeWidth = currentRange.end - currentRange.start;
      
      if (rangeWidth > 10000000) {
        const density = await apiClient.getDensity(
          sample.id,
          currentRange.chromosome,
          currentRange.start,
          currentRange.end
        );
        setDensityData(density);
        setVariants([]);
      } else {
        const [variantResponse, density] = await Promise.all([
          apiClient.queryVariants({
            sampleId: sample.id,
            chromosome: currentRange.chromosome,
            start: currentRange.start,
            end: currentRange.end,
            filters: {
              variantTypes: filters.variantTypes.length > 0 ? filters.variantTypes : undefined,
              consequences: filters.consequences.length > 0 ? filters.consequences : undefined,
              minAf: filters.minAf > 0 ? filters.minAf : undefined,
              genes: filters.genes.length > 0 ? filters.genes : undefined,
            },
            limit: 100000,
          }),
          apiClient.getDensity(
            sample.id,
            currentRange.chromosome,
            currentRange.start,
            currentRange.end
          ),
        ]);

        setVariants(variantResponse.variants);
        setDensityData(density);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load variants');
    } finally {
      setIsLoading(false);
    }
  }, [sample, currentRange, filters, setIsLoading, setError]);

  useEffect(() => {
    loadVariants();
  }, [loadVariants]);

  useEffect(() => {
    const rangeWidth = currentRange.end - currentRange.start;
    const basesPerPixel = rangeWidth / browserWidth;
    
    let level = 0;
    if (basesPerPixel < 10) level = 6;
    else if (basesPerPixel < 100) level = 5;
    else if (basesPerPixel < 1000) level = 4;
    else if (basesPerPixel < 10000) level = 3;
    else if (basesPerPixel < 100000) level = 2;
    else if (basesPerPixel < 1000000) level = 1;
    
    setZoomLevel(level);
  }, [currentRange, browserWidth, setZoomLevel]);

  const handleRangeChange = useCallback(
    (range: GenomeRange) => {
      setCurrentRange(range);
    },
    [setCurrentRange]
  );

  const handleWheel = useCallback(
    (e: React.WheelEvent) => {
      e.preventDefault();
      
      const rect = containerRef.current?.getBoundingClientRect();
      if (!rect) return;

      const mouseX = e.clientX - rect.left - 64;
      const factor = e.deltaY > 0 ? 0.8 : 1.25;
      
      const rangeWidth = currentRange.end - currentRange.start;
      const centerPosition = currentRange.start + (mouseX / (browserWidth - 64)) * rangeWidth;
      
      const newWidth = rangeWidth / factor;
      const chrSize = CHROMOSOMES_HG38.find((c) => c.name === currentRange.chromosome)?.size || 0;
      
      const newStart = Math.max(0, Math.min(chrSize - newWidth, centerPosition - newWidth / 2));
      const newEnd = Math.min(chrSize, newStart + newWidth);

      setCurrentRange({
        ...currentRange,
        start: Math.floor(newStart),
        end: Math.floor(newEnd),
      });
    },
    [currentRange, browserWidth, setCurrentRange]
  );

  const handlePan = useCallback(
    (deltaX: number) => {
      const rangeWidth = currentRange.end - currentRange.start;
      const deltaPosition = (deltaX / (browserWidth - 64)) * rangeWidth;
      const chrSize = CHROMOSOMES_HG38.find((c) => c.name === currentRange.chromosome)?.size || 0;
      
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

      setCurrentRange({
        ...currentRange,
        start: Math.floor(newStart),
        end: Math.floor(newEnd),
      });
    },
    [currentRange, browserWidth, setCurrentRange]
  );

  const [isDragging, setIsDragging] = useState(false);
  const [lastMouseX, setLastMouseX] = useState(0);

  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    setIsDragging(true);
    setLastMouseX(e.clientX);
  }, []);

  const handleMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (isDragging) {
        const deltaX = e.clientX - lastMouseX;
        handlePan(deltaX);
        setLastMouseX(e.clientX);
      }
    },
    [isDragging, lastMouseX, handlePan]
  );

  const handleMouseUp = useCallback(() => {
    setIsDragging(false);
  }, []);

  const handleChromosomeChange = useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const chromosome = e.target.value;
      const chrSize = CHROMOSOMES_HG38.find((c) => c.name === chromosome)?.size || 0;
      setCurrentRange({
        chromosome,
        start: 0,
        end: chrSize,
      });
    },
    [setCurrentRange]
  );

  const axisTicks = useMemo(() => {
    const ticks = [];
    const rangeWidth = currentRange.end - currentRange.start;
    const tickCount = 10;
    const tickStep = rangeWidth / tickCount;

    for (let i = 0; i <= tickCount; i++) {
      const position = currentRange.start + i * tickStep;
      ticks.push({
        position,
        x: scaleToViewport(position, currentRange.start, currentRange.end, 0, browserWidth - 64),
        label: formatPosition(position),
      });
    }
    return ticks;
  }, [currentRange, browserWidth]);

  const handleZoomIn = () => {
    const rangeWidth = currentRange.end - currentRange.start;
    const center = (currentRange.start + currentRange.end) / 2;
    const newWidth = rangeWidth / 2;
    const chrSize = CHROMOSOMES_HG38.find((c) => c.name === currentRange.chromosome)?.size || 0;
    
    setCurrentRange({
      ...currentRange,
      start: Math.max(0, Math.floor(center - newWidth / 2)),
      end: Math.min(chrSize, Math.ceil(center + newWidth / 2)),
    });
  };

  const handleZoomOut = () => {
    const rangeWidth = currentRange.end - currentRange.start;
    const center = (currentRange.start + currentRange.end) / 2;
    const newWidth = rangeWidth * 2;
    const chrSize = CHROMOSOMES_HG38.find((c) => c.name === currentRange.chromosome)?.size || 0;
    
    setCurrentRange({
      ...currentRange,
      start: Math.max(0, Math.floor(center - newWidth / 2)),
      end: Math.min(chrSize, Math.ceil(center + newWidth / 2)),
    });
  };

  return (
    <div
      ref={containerRef}
      className="w-full h-full flex flex-col bg-deep-space"
      onWheel={handleWheel}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      style={{ cursor: isDragging ? 'grabbing' : 'default' }}
    >
      <div className="flex items-center gap-4 p-4 border-b border-deep-sea">
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-400">Chromosome:</label>
          <select
            value={currentRange.chromosome}
            onChange={handleChromosomeChange}
            className="input-field text-sm"
          >
            {CHROMOSOMES_HG38.map((chr) => (
              <option key={chr.name} value={chr.name}>
                {chr.name}
              </option>
            ))}
          </select>
        </div>

        <div className="text-sm text-gray-300 font-mono">
          {formatRange(currentRange.start, currentRange.end)}
        </div>

        <div className="flex items-center gap-1 ml-auto">
          <button onClick={handleZoomOut} className="btn-secondary px-3 py-1 text-sm">
            −
          </button>
          <span className="text-sm text-gray-400 w-24 text-center">
            Zoom: {zoomLevel}x
          </span>
          <button onClick={handleZoomIn} className="btn-secondary px-3 py-1 text-sm">
            +
          </button>
        </div>

        {selectedVariants.length > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-sm text-molecule-orange">
              {selectedVariants.length} selected
            </span>
            <button onClick={clearSelection} className="text-xs text-gray-400 hover:text-white">
              Clear
            </button>
          </div>
        )}
      </div>

      <div className="px-4 py-2">
        <Ideogram
          chromosome={currentRange.chromosome}
          currentRange={currentRange}
          width={browserWidth}
          height={ideogramHeight}
          onRangeChange={handleRangeChange}
        />
      </div>

      <div className="px-4" style={{ height: axisHeight }}>
        <svg width={browserWidth} height={axisHeight}>
          <g transform="translate(64, 0)">
            <line
              x1={0}
              y1={axisHeight / 2}
              x2={browserWidth - 64}
              y2={axisHeight / 2}
              stroke="#2D3748"
              strokeWidth={1}
            />
            {axisTicks.map((tick, i) => (
              <g key={i}>
                <line
                  x1={tick.x}
                  y1={axisHeight / 2 - 5}
                  x2={tick.x}
                  y2={axisHeight / 2 + 5}
                  stroke="#4A5568"
                  strokeWidth={1}
                />
                <text
                  x={tick.x}
                  y={axisHeight / 2 + 20}
                  textAnchor="middle"
                  className="text-xs fill-gray-500 font-mono"
                >
                  {tick.label}
                </text>
              </g>
            ))}
          </g>
        </svg>
      </div>

      <div
        className="flex-1 px-4"
        onMouseDown={handleMouseDown}
        style={{ cursor: isDragging ? 'grabbing' : 'grab' }}
      >
        {isLoading ? (
          <div className="flex items-center justify-center h-full">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-molecule-orange"></div>
            <span className="ml-3 text-gray-400">Loading variants...</span>
          </div>
        ) : (
          <VariantTrack
            variants={variants}
            densityData={densityData}
            currentRange={currentRange}
            width={browserWidth}
            height={trackHeight}
          />
        )}
      </div>

      <div className="p-4 border-t border-deep-sea text-xs text-gray-500">
        <div className="flex items-center justify-between">
          <span>
            Sample: {sample.name} | {variants.length.toLocaleString()} variants shown |{' '}
            {sample.variantCount?.toLocaleString()} total
          </span>
          <span>
            Resolution: {((currentRange.end - currentRange.start) / (browserWidth - 64)).toFixed(0)} bp/px
          </span>
        </div>
      </div>
    </div>
  );
};
