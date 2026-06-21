import React, { useMemo, useState } from 'react';
import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ZAxis,
  Cell,
} from 'recharts';
import type { PathwayEnrichmentResponse, PathwayResult } from '@/types/analysis';
import { generateBubbleColor, generateBubbleSize } from '@/utils/visualization';

interface PathwayBubbleChartProps {
  data: PathwayEnrichmentResponse;
  width?: number;
  height?: number;
}

export const PathwayBubbleChart: React.FC<PathwayBubbleChartProps> = ({
  data,
  width = 800,
  height = 500,
}) => {
  const [selectedDatabase, setSelectedDatabase] = useState<'all' | 'KEGG' | 'Reactome'>('all');

  const chartData = useMemo(() => {
    if (!data.pathways) return [];

    let pathways = data.pathways;
    if (selectedDatabase !== 'all') {
      pathways = pathways.filter((p) => p.database === selectedDatabase);
    }

    return pathways
      .slice(0, 30)
      .map((pathway) => ({
        ...pathway,
        x: pathway.geneRatio,
        y: -Math.log10(pathway.adjustedPValue),
        z: pathway.geneCount,
      }))
      .sort((a, b) => b.adjustedPValue - a.adjustedPValue);
  }, [data, selectedDatabase]);

  const maxGeneCount = useMemo(() => {
    return Math.max(...chartData.map((d) => d.geneCount), 1);
  }, [chartData]);

  const customTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload: typeof chartData[0] }> }) => {
    if (active && payload && payload.length) {
      const d = payload[0].payload;
      return (
        <div className="bg-deep-space border border-deep-sea rounded-lg p-3 text-xs max-w-sm">
          <div className="font-semibold text-gray-100 mb-1">{d.name}</div>
          <div className="text-gray-400 mb-2">
            <span className="text-cyber-teal">{d.database}</span> • {d.id}
          </div>
          <div className="space-y-1">
            <div className="flex justify-between">
              <span className="text-gray-400">Gene Count:</span>
              <span className="text-gray-200">{d.geneCount}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-400">Gene Ratio:</span>
              <span className="text-gray-200">{(d.geneRatio * 100).toFixed(2)}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-400">Adjusted p-value:</span>
              <span className="text-molecule-orange font-mono">{d.adjustedPValue.toExponential(2)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-400">Enrichment:</span>
              <span className="text-cyber-teal">{d.enrichmentFactor.toFixed(2)}x</span>
            </div>
          </div>
          <div className="mt-2 pt-2 border-t border-deep-sea">
            <div className="text-gray-400 mb-1">Genes:</div>
            <div className="text-gray-300 font-mono text-xs break-all">
              {d.genes.slice(0, 5).join(', ')}
              {d.genes.length > 5 && ` +${d.genes.length - 5} more`}
            </div>
          </div>
        </div>
      );
    }
    return null;
  };

  if (!data.pathways || data.pathways.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        No pathway enrichment data available
      </div>
    );
  }

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-100">Pathway Enrichment Analysis</h3>
        <div className="flex items-center gap-4">
          <div className="flex gap-1 text-xs">
            {(['all', 'KEGG', 'Reactome'] as const).map((db) => (
              <button
                key={db}
                onClick={() => setSelectedDatabase(db)}
                className={`px-3 py-1 rounded ${
                  selectedDatabase === db
                    ? 'bg-molecule-orange text-white'
                    : 'bg-deep-sea text-gray-400 hover:text-white'
                }`}
              >
                {db === 'all' ? 'All' : db}
              </button>
            ))}
          </div>
          <div className="text-xs text-gray-400">
            {data.significantCount} of {data.totalPathways} significant
          </div>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={height}>
        <ScatterChart margin={{ top: 20, right: 30, bottom: 20, left: 60 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2D3748" />
          <XAxis
            type="number"
            dataKey="x"
            name="Gene Ratio"
            tick={{ fill: '#9CA3AF', fontSize: 11 }}
            tickFormatter={(value) => `${(value * 100).toFixed(0)}%`}
            label={{
              value: 'Gene Ratio (%)',
              position: 'bottom',
              fill: '#9CA3AF',
              fontSize: 12,
            }}
          />
          <YAxis
            type="number"
            dataKey="y"
            name="-log10(p-value)"
            tick={{ fill: '#9CA3AF', fontSize: 11 }}
            label={{
              value: '-log10(Adjusted p-value)',
              angle: -90,
              position: 'insideLeft',
              fill: '#9CA3AF',
              fontSize: 12,
            }}
          />
          <ZAxis
            type="number"
            dataKey="z"
            range={[30, 500]}
            domain={[0, maxGeneCount]}
          />
          <Tooltip content={customTooltip} cursor={{ strokeDasharray: '3 3' }} />
          <Scatter name="Pathways" data={chartData} isAnimationActive>
            {chartData.map((entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={generateBubbleColor(entry.adjustedPValue, entry.enrichmentFactor)}
                fillOpacity={0.7}
                stroke={entry.database === 'KEGG' ? '#FF6B35' : '#00D4FF'}
                strokeWidth={1}
              />
            ))}
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>

      <div className="flex items-center justify-center gap-8 mt-4 text-xs text-gray-400">
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full border border-molecule-orange bg-molecule-orange bg-opacity-30"></div>
          <span>KEGG</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full border border-cyber-teal bg-cyber-teal bg-opacity-30"></div>
          <span>Reactome</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-gray-600"></div>
          <span>Size = Gene Count</span>
        </div>
      </div>
    </div>
  );
};
