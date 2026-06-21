import React, { useMemo, useState } from 'react';
import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  Cell,
} from 'recharts';
import type { PhenotypeAssociationResponse } from '@/types/analysis';
import { CHROMOSOMES_HG38 } from '@/types';

interface ManhattanPlotProps {
  data: PhenotypeAssociationResponse;
  width?: number;
  height?: number;
}

export const ManhattanPlot: React.FC<ManhattanPlotProps> = ({ data, width = 900, height = 400 }) => {
  const [highlightGene, setHighlightGene] = useState<string | null>(null);

  const chromosomeOffsets = useMemo(() => {
    const offsets: Record<string, number> = {};
    let currentOffset = 0;
    CHROMOSOMES_HG38.forEach((chr) => {
      offsets[chr.name] = currentOffset;
      currentOffset += chr.size;
    });
    return offsets;
  }, []);

  const chromosomePositions = useMemo(() => {
    const positions: { name: string; x: number }[] = [];
    CHROMOSOMES_HG38.forEach((chr) => {
      positions.push({
        name: chr.name.replace('chr', ''),
        x: chromosomeOffsets[chr.name] + chr.size / 2,
      });
    });
    return positions;
  }, [chromosomeOffsets]);

  const plotData = useMemo(() => {
    if (!data.manhattanData) return [];

    return data.manhattanData.map((point) => ({
      ...point,
      x: (chromosomeOffsets[point.chromosome] || 0) + point.position,
      y: point.logPValue,
      chromosomeNum: point.chromosome.replace('chr', ''),
    }));
  }, [data, chromosomeOffsets]);

  const chromosomeColors = useMemo(() => {
    return CHROMOSOMES_HG38.map((_, i) =>
      i % 2 === 0 ? '#0A2463' : '#1A1A2E'
    );
  }, []);

  const getColor = (chromosome: string, isSignificant: boolean, gene?: string) => {
    if (highlightGene && gene === highlightGene) {
      return '#FF6B35';
    }
    if (isSignificant) {
      return '#E74C3C';
    }
    const chrIndex = CHROMOSOMES_HG38.findIndex((c) => c.name === chromosome);
    return chromosomeColors[chrIndex % chromosomeColors.length];
  };

  const customTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload: typeof plotData[0] & { gene?: string; consequence?: string } }> }) => {
    if (active && payload && payload.length) {
      const d = payload[0].payload;
      return (
        <div className="bg-deep-space border border-deep-sea rounded-lg p-3 text-xs">
          <div className="font-mono text-gray-100 mb-1">
            {d.chromosome}:{d.position.toLocaleString()}
          </div>
          {d.gene && (
            <div className="text-cyber-teal mb-1 cursor-pointer hover:underline" onClick={() => setHighlightGene(d.gene!)}>
              Gene: {d.gene}
            </div>
          )}
          {d.consequence && (
            <div className="text-gray-300 mb-2">Consequence: {d.consequence}</div>
          )}
          <div className="flex justify-between gap-4">
            <span className="text-gray-400">-log10(p):</span>
            <span className="text-molecule-orange font-bold">{d.y.toFixed(2)}</span>
          </div>
          {d.isSignificant && (
            <div className="text-red-400 mt-1">✓ Significant</div>
          )}
        </div>
      );
    }
    return null;
  };

  const topHits = useMemo(() => {
    return data.results
      ?.filter((r) => r.pValue < 5e-8)
      .sort((a, b) => a.pValue - b.pValue)
      .slice(0, 10);
  }, [data]);

  const totalSize = useMemo(() => {
    return CHROMOSOMES_HG38.reduce((sum, chr) => sum + chr.size, 0);
  }, []);

  if (!data.manhattanData || data.manhattanData.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        No GWAS data available
      </div>
    );
  }

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-100">Manhattan Plot</h3>
        <div className="flex items-center gap-6 text-xs">
          <div className="text-gray-400">
            λ<sub>GC</sub>: <span className="text-cyber-teal font-mono">{data.lambdaGC?.toFixed(3)}</span>
          </div>
          <div className="text-gray-400">
            Significant: <span className="text-molecule-orange font-bold">{data.significantCount}</span>
          </div>
          <div className="text-gray-400">
            Total: <span className="text-gray-200">{data.totalVariants?.toLocaleString()}</span>
          </div>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={height}>
        <ScatterChart margin={{ top: 20, right: 30, bottom: 40, left: 60 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2D3748" vertical={false} />
          <XAxis
            type="number"
            domain={[0, totalSize]}
            ticks={chromosomePositions.map((p) => p.x)}
            tickFormatter={(value, index) => chromosomePositions[index]?.name || ''}
            tick={{ fill: '#9CA3AF', fontSize: 10 }}
            axisLine={{ stroke: '#4A5568' }}
            tickLine={{ stroke: '#4A5568' }}
          />
          <YAxis
            type="number"
            domain={[0, 'auto']}
            tick={{ fill: '#9CA3AF', fontSize: 11 }}
            label={{
              value: '-log10(p-value)',
              angle: -90,
              position: 'insideLeft',
              fill: '#9CA3AF',
              fontSize: 12,
            }}
          />
          <Tooltip content={customTooltip} cursor={{ strokeDasharray: '3 3' }} />
          <ReferenceLine
            y={-Math.log10(5e-8)}
            stroke="#E74C3C"
            strokeDasharray="5 5"
            strokeWidth={1}
            label={{
              value: 'p = 5e-8',
              fill: '#E74C3C',
              fontSize: 10,
              position: 'right',
            }}
          />
          <Scatter name="Variants" data={plotData} isAnimationActive={false}>
            {plotData.map((entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={getColor(entry.chromosome, entry.isSignificant, (entry as unknown as { gene?: string }).gene)}
                fillOpacity={entry.isSignificant ? 0.9 : 0.6}
              />
            ))}
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>

      {topHits && topHits.length > 0 && (
        <div className="mt-6">
          <h4 className="text-sm font-semibold text-gray-300 mb-3">Top Hits</h4>
          <div className="grid grid-cols-2 gap-3 max-h-40 overflow-y-auto">
            {topHits.map((hit, i) => (
              <div
                key={i}
                className="flex items-center justify-between p-2 bg-deep-sea bg-opacity-30 rounded text-xs cursor-pointer hover:bg-opacity-50"
                onClick={() => setHighlightGene(hit.gene || null)}
              >
                <div>
                  <span className="text-gray-400 font-mono">{hit.chromosome}:{hit.position.toLocaleString()}</span>
                  {hit.gene && <span className="text-cyber-teal ml-2">{hit.gene}</span>}
                </div>
                <span className="text-molecule-orange font-mono">p={hit.pValue.toExponential(1)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {highlightGene && (
        <div className="mt-4 flex items-center gap-2 text-xs">
          <span className="text-gray-400">Highlighting:</span>
          <span className="text-molecule-orange font-semibold">{highlightGene}</span>
          <button
            onClick={() => setHighlightGene(null)}
            className="text-gray-400 hover:text-white"
          >
            ✕
          </button>
        </div>
      )}
    </div>
  );
};
