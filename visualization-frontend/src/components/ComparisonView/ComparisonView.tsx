import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { DeckGL } from '@deck.gl/react';
import { OrthographicView } from '@deck.gl/core';
import type { Layer } from '@deck.gl/core';
import { Ideogram } from '@/components/Ideogram';
import { VariantLayer, VariantData } from '@/layers/VariantLayer';
import { ConnectionLayer, createConnectionData, ConnectionData } from '@/layers/ConnectionLayer';
import { useComparisonStore } from '@/stores/useComparisonStore';
import { useGenomeStore } from '@/stores/useGenomeStore';
import { apiClient } from '@/api/client';
import { scaleToViewport, formatRange, formatPosition } from '@/utils/genome';
import { generateVariantTooltip, getVariantColor } from '@/utils/visualization';
import { CHROMOSOMES_HG38 } from '@/types';
import type { GenomeRange, Sample, ComparisonVariant } from '@/types';

interface ComparisonViewProps {
  sample1: Sample;
  sample2: Sample;
}

export const ComparisonView: React.FC<ComparisonViewProps> = ({ sample1, sample2 }) => {
  const {
    currentRange,
    setCurrentRange,
    comparisonVariants,
    setComparisonVariants,
    showConnections,
    setShowConnections,
    highlightSomaticOnly,
    setHighlightSomaticOnly,
    isLoading,
    setIsLoading,
  } = useComparisonStore();

  const { setError } = useGenomeStore();
  const [tooltip, setTooltip] = useState<{
    x: number;
    y: number;
    content: string;
  } | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(1200);

  const track1Y = 150;
  const track2Y = 350;
  const trackHeight = 150;
  const ideogramHeight = 60;
  const axisHeight = 40;

  useEffect(() => {
    const updateWidth = () => {
      if (containerRef.current) {
        setContainerWidth(containerRef.current.clientWidth);
      }
    };
    updateWidth();
    window.addEventListener('resize', updateWidth);
    return () => window.removeEventListener('resize', updateWidth);
  }, []);

  const loadComparisonData = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const data = await apiClient.compareSamples({
        sample1Id: sample1.id,
        sample2Id: sample2.id,
        chromosome: currentRange.chromosome,
        start: currentRange.start,
        end: currentRange.end,
      });
      setComparisonVariants(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load comparison data');
    } finally {
      setIsLoading(false);
    }
  }, [sample1, sample2, currentRange, setComparisonVariants, setIsLoading, setError]);

  useEffect(() => {
    loadComparisonData();
  }, [loadComparisonData]);

  const filteredVariants = useMemo(() => {
    if (highlightSomaticOnly) {
      return comparisonVariants.filter((v) => v.isSomatic);
    }
    return comparisonVariants;
  }, [comparisonVariants, highlightSomaticOnly]);

  const track1Data = useMemo<VariantData[]>(() => {
    return filteredVariants
      .filter((v) => v.sample1Variant)
      .map((v) => ({
        ...v.sample1Variant!,
        position: [
          scaleToViewport(v.position, currentRange.start, currentRange.end, 0, containerWidth - 64),
          track1Y + (Math.random() - 0.5) * 60,
        ],
      }));
  }, [filteredVariants, currentRange, containerWidth, track1Y]);

  const track2Data = useMemo<VariantData[]>(() => {
    return filteredVariants
      .filter((v) => v.sample2Variant)
      .map((v) => ({
        ...v.sample2Variant!,
        position: [
          scaleToViewport(v.position, currentRange.start, currentRange.end, 0, containerWidth - 64),
          track2Y + (Math.random() - 0.5) * 60,
        ],
      }));
  }, [filteredVariants, currentRange, containerWidth, track2Y]);

  const connectionData = useMemo<ConnectionData[]>(() => {
    if (!showConnections) return [];
    return createConnectionData(
      filteredVariants,
      track1Y,
      track2Y,
      highlightSomaticOnly
    ).map((d) => ({
      ...d,
      sourcePosition: [
        scaleToViewport(d.variant.position, currentRange.start, currentRange.end, 0, containerWidth - 64),
        track1Y,
      ],
      targetPosition: [
        scaleToViewport(d.variant.position, currentRange.start, currentRange.end, 0, containerWidth - 64),
        track2Y,
      ],
    }));
  }, [filteredVariants, showConnections, highlightSomaticOnly, currentRange, containerWidth, track1Y, track2Y]);

  const handleHover = useCallback(
    (info: { object: VariantData | null; x: number; y: number }) => {
      if (info.object) {
        setTooltip({
          x: info.x + 64,
          y: info.y,
          content: generateVariantTooltip(info.object),
        });
      } else {
        setTooltip(null);
      }
    },
    []
  );

  const handleConnectionHover = useCallback(
    (info: { object: ConnectionData | null; x: number; y: number }) => {
      if (info.object) {
        const v = info.object.variant;
        const content = `
          <strong>${v.chromosome}:${v.position.toLocaleString()}</strong><br>
          ${v.ref} → ${v.alt}<br>
          ${v.isSomatic ? '<span style="color:#FF6B35">Somatic mutation</span>' : 'Shared variant'}<br>
          ${v.sample1Variant ? `Sample 1: ${v.sample1Variant.consequence}` : 'Not present'}<br>
          ${v.sample2Variant ? `Sample 2: ${v.sample2Variant.consequence}` : 'Not present'}
        `;
        setTooltip({ x: info.x + 64, y: info.y, content });
      } else {
        setTooltip(null);
      }
    },
    []
  );

  const layers = useMemo<Layer[]>(() => {
    const result: Layer[] = [];

    if (connectionData.length > 0) {
      result.push(
        new ConnectionLayer({
          id: 'comparison-connections',
          data: connectionData,
          onHover: handleConnectionHover,
        })
      );
    }

    if (track1Data.length > 0) {
      result.push(
        new VariantLayer({
          id: 'sample1-variants',
          data: track1Data,
          zoomLevel: 3,
          getFillColor: (d) => {
            const colorHex = getVariantColor(d);
            const rgb = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(colorHex);
            return rgb ? [parseInt(rgb[1], 16), parseInt(rgb[2], 16), parseInt(rgb[3], 16), 255] : [255, 255, 255, 255];
          },
          getRadius: (d) => d.variantType === 'SV' ? 8 : d.variantType === 'INDEL' ? 6 : 4,
          onHover: handleHover,
        })
      );
    }

    if (track2Data.length > 0) {
      result.push(
        new VariantLayer({
          id: 'sample2-variants',
          data: track2Data,
          zoomLevel: 3,
          getFillColor: (d) => {
            const colorHex = getVariantColor(d);
            const rgb = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(colorHex);
            return rgb ? [parseInt(rgb[1], 16), parseInt(rgb[2], 16), parseInt(rgb[3], 16), 255] : [255, 255, 255, 255];
          },
          getRadius: (d) => d.variantType === 'SV' ? 8 : d.variantType === 'INDEL' ? 6 : 4,
          onHover: handleHover,
        })
      );
    }

    return result;
  }, [connectionData, track1Data, track2Data, handleHover, handleConnectionHover]);

  const viewState = useMemo(
    () => ({
      target: [containerWidth / 2, 250, 0],
      zoom: 0,
    }),
    [containerWidth]
  );

  const view = useMemo(
    () =>
      new OrthographicView({
        id: 'comparison-view',
        controller: false,
        width: containerWidth,
        height: 500,
      }),
    [containerWidth]
  );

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

  const handleRangeChange = useCallback(
    (range: GenomeRange) => {
      setCurrentRange(range);
    },
    [setCurrentRange]
  );

  const stats = useMemo(() => {
    const total = comparisonVariants.length;
    const shared = comparisonVariants.filter((v) => v.isShared).length;
    const somatic = comparisonVariants.filter((v) => v.isSomatic).length;
    const sample1Only = comparisonVariants.filter((v) => v.sample1Variant && !v.sample2Variant).length;
    const sample2Only = comparisonVariants.filter((v) => v.sample2Variant && !v.sample1Variant).length;
    return { total, shared, somatic, sample1Only, sample2Only };
  }, [comparisonVariants]);

  return (
    <div
      ref={containerRef}
      className="w-full h-full flex flex-col bg-deep-space"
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

        <div className="flex items-center gap-4 ml-auto">
          <label className="flex items-center gap-2 text-sm text-gray-400">
            <input
              type="checkbox"
              checked={showConnections}
              onChange={(e) => setShowConnections(e.target.checked)}
              className="accent-molecule-orange"
            />
            Show connections
          </label>
          <label className="flex items-center gap-2 text-sm text-gray-400">
            <input
              type="checkbox"
              checked={highlightSomaticOnly}
              onChange={(e) => setHighlightSomaticOnly(e.target.checked)}
              className="accent-molecule-orange"
            />
            Somatic only
          </label>
        </div>
      </div>

      <div className="flex gap-4 p-4 border-b border-deep-sea">
        <div className="card flex-1">
          <div className="text-xs text-gray-400 mb-1">Sample 1</div>
          <div className="font-semibold text-cyber-teal">{sample1.name}</div>
          <div className="text-xs text-gray-500">{sample1.variantCount?.toLocaleString()} variants</div>
        </div>
        <div className="card flex-1 text-center">
          <div className="text-2xl font-bold text-molecule-orange">{stats.somatic}</div>
          <div className="text-xs text-gray-400">Somatic mutations</div>
        </div>
        <div className="card flex-1 text-center">
          <div className="text-2xl font-bold text-cyber-teal">{stats.shared}</div>
          <div className="text-xs text-gray-400">Shared variants</div>
        </div>
        <div className="card flex-1">
          <div className="text-xs text-gray-400 mb-1">Sample 2</div>
          <div className="font-semibold text-molecule-orange">{sample2.name}</div>
          <div className="text-xs text-gray-500">{sample2.variantCount?.toLocaleString()} variants</div>
        </div>
      </div>

      <div className="px-4 py-2">
        <Ideogram
          chromosome={currentRange.chromosome}
          currentRange={currentRange}
          width={containerWidth}
          height={ideogramHeight}
          onRangeChange={handleRangeChange}
        />
      </div>

      <div className="px-4" style={{ height: axisHeight }}>
        <svg width={containerWidth} height={axisHeight}>
          <g transform="translate(64, 0)">
            <line
              x1={0}
              y1={axisHeight / 2}
              x2={containerWidth - 64}
              y2={axisHeight / 2}
              stroke="#2D3748"
              strokeWidth={1}
            />
            {Array.from({ length: 11 }).map((_, i) => {
              const position = currentRange.start + (i / 10) * (currentRange.end - currentRange.start);
              const x = scaleToViewport(position, currentRange.start, currentRange.end, 0, containerWidth - 64);
              return (
                <g key={i}>
                  <line x1={x} y1={axisHeight / 2 - 5} x2={x} y2={axisHeight / 2 + 5} stroke="#4A5568" />
                  <text x={x} y={axisHeight / 2 + 20} textAnchor="middle" className="text-xs fill-gray-500 font-mono">
                    {formatPosition(position)}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>

      <div className="flex-1 px-4 relative">
        {isLoading ? (
          <div className="flex items-center justify-center h-full">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-molecule-orange"></div>
            <span className="ml-3 text-gray-400">Loading comparison data...</span>
          </div>
        ) : (
          <div className="relative" style={{ height: 500 }}>
            <div className="absolute left-0 top-0 bottom-0 w-16 flex flex-col justify-around">
              <div className="text-xs text-cyber-teal transform -rotate-90 origin-center">{sample1.name}</div>
              <div className="text-xs text-molecule-orange transform -rotate-90 origin-center">{sample2.name}</div>
            </div>

            <svg className="absolute left-16 right-0 top-0 bottom-0" style={{ width: containerWidth - 64 }}>
              <line x1={0} y1={track1Y - trackHeight / 2} x2={containerWidth - 64} y2={track1Y - trackHeight / 2} stroke="#2D3748" strokeWidth={1} />
              <line x1={0} y1={track1Y + trackHeight / 2} x2={containerWidth - 64} y2={track1Y + trackHeight / 2} stroke="#2D3748" strokeWidth={1} />
              <line x1={0} y1={track2Y - trackHeight / 2} x2={containerWidth - 64} y2={track2Y - trackHeight / 2} stroke="#2D3748" strokeWidth={1} />
              <line x1={0} y1={track2Y + trackHeight / 2} x2={containerWidth - 64} y2={track2Y + trackHeight / 2} stroke="#2D3748" strokeWidth={1} />
              
              <text x={10} y={track1Y - trackHeight / 2 - 5} className="text-xs fill-gray-500">Sample 1</text>
              <text x={10} y={track2Y - trackHeight / 2 - 5} className="text-xs fill-gray-500">Sample 2</text>
            </svg>

            <div className="absolute left-16 right-0 top-0 bottom-0">
              <DeckGL
                views={view}
                viewState={viewState}
                layers={layers}
                width={containerWidth - 64}
                height={500}
              />
            </div>

            {tooltip && (
              <div
                className="absolute z-50 px-3 py-2 bg-deep-space border border-deep-sea rounded-lg text-xs text-gray-100 pointer-events-none shadow-xl max-w-xs"
                style={{
                  left: tooltip.x + 16,
                  top: tooltip.y,
                  transform: 'translateY(-50%)',
                }}
                dangerouslySetInnerHTML={{ __html: tooltip.content }}
              />
            )}
          </div>
        )}
      </div>

      <div className="p-4 border-t border-deep-sea text-xs text-gray-500">
        <div className="flex items-center gap-6">
          <span>Total variants: {stats.total.toLocaleString()}</span>
          <span className="text-cyber-teal">Sample 1 only: {stats.sample1Only}</span>
          <span className="text-molecule-orange">Sample 2 only: {stats.sample2Only}</span>
          <span>Shared: {stats.shared}</span>
          <span className="text-red-400">Somatic: {stats.somatic}</span>
        </div>
      </div>
    </div>
  );
};
