import React, { useMemo } from 'react';
import {
  Heatmap,
  HeatmapChart,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import type { LDAnalysisResponse } from '@/types/analysis';
import { generateHeatmapColor } from '@/utils/visualization';

interface LDHeatmapProps {
  data: LDAnalysisResponse;
  width?: number;
  height?: number;
}

export const LDHeatmap: React.FC<LDHeatmapProps> = ({ data, width = 600, height = 500 }) => {
  const chartData = useMemo(() => {
    if (!data.matrix || !data.variantIds) return [];

    const result: Array<{
      x: string;
      y: string;
      r2: number;
      xLabel: string;
      yLabel: string;
    }> = [];

    data.variantIds.forEach((xId, i) => {
      data.variantIds.forEach((yId, j) => {
        if (i >= j) {
          let r2 = data.matrix[i][j];
          r2 = Math.max(0, Math.min(1, r2));
          r2 = Math.round(r2 * 10000) / 10000;
          result.push({
            x: xId,
            y: yId,
            r2,
            xLabel: `${data.chromosomes[i]}:${data.positions[i].toLocaleString()}`,
            yLabel: `${data.chromosomes[j]}:${data.positions[j].toLocaleString()}`,
          });
        }
      });
    });

    return result;
  }, [data]);

  const xLabels = useMemo(() => {
    return data.variantIds?.map((id, i) => ({
      id,
      label: `${data.chromosomes[i]}:${(data.positions[i] / 1000).toFixed(1)}k`,
    })) || [];
  }, [data]);

  const customTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload: typeof chartData[0] }> }) => {
    if (active && payload && payload.length) {
      const d = payload[0].payload;
      return (
        <div className="bg-deep-space border border-deep-sea rounded-lg p-3 text-xs">
          <div className="text-gray-300 font-mono mb-1">{d.xLabel}</div>
          <div className="text-gray-300 font-mono mb-2">vs</div>
          <div className="text-gray-300 font-mono mb-2">{d.yLabel}</div>
          <div className="text-cyber-teal font-bold">r² = {d.r2.toFixed(3)}</div>
        </div>
      );
    }
    return null;
  };

  if (!data.matrix || data.matrix.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        No LD data available
      </div>
    );
  }

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-100">Linkage Disequilibrium (r²)</h3>
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <span>0</span>
          <div className="w-24 h-3 rounded" style={{
            background: 'linear-gradient(to right, #4A5568, #0A2463, #00D4FF, #FF6B35, #E74C3C)'
          }}></div>
          <span>1</span>
        </div>
      </div>
      
      <ResponsiveContainer width="100%" height={height}>
        <HeatmapChart data={chartData}>
          <XAxis
            type="category"
            dataKey="x"
            tick={{ fill: '#9CA3AF', fontSize: 10 }}
            interval={0}
            angle={-45}
            textAnchor="end"
            height={60}
            tickFormatter={(value) => {
              const label = xLabels.find((l) => l.id === value);
              return label?.label || value;
            }}
          />
          <YAxis
            type="category"
            dataKey="y"
            tick={{ fill: '#9CA3AF', fontSize: 10 }}
            interval={0}
            width={80}
            tickFormatter={(value) => {
              const label = xLabels.find((l) => l.id === value);
              return label?.label || value;
            }}
          />
          <Tooltip content={customTooltip} cursor={false} />
          <Heatmap
            radius={4}
            dataKey="r2"
            opacity={0.9}
            cell={{ stroke: '#1A1A2E', strokeWidth: 1 }}
            fill={(entry: typeof chartData[0]) => generateHeatmapColor(entry.r2, 0, 1)}
          />
        </HeatmapChart>
      </ResponsiveContainer>
    </div>
  );
};
