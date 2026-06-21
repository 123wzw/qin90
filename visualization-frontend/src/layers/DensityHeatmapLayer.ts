import { HeatmapLayer, HeatmapLayerProps } from '@deck.gl/aggregation-layers';
import type { DensityPoint } from '@/types';

export interface DensityData {
  position: [number, number];
  count: number;
}

interface DensityHeatmapLayerProps {
  id?: string;
  data: DensityData[];
  getPosition?: (d: DensityData) => [number, number];
  getWeight?: (d: DensityData) => number;
  radiusPixels?: number;
  colorRange?: number[][];
  threshold?: number;
  intensity?: number;
}

const DEFAULT_COLOR_RANGE = [
  [255, 255, 255, 0],
  [0, 212, 255, 50],
  [0, 212, 255, 100],
  [10, 36, 99, 150],
  [255, 107, 53, 200],
  [231, 76, 60, 255],
];

const defaultProps: DensityHeatmapLayerProps = {
  id: 'density-heatmap',
  data: [],
  getPosition: (d) => d.position,
  getWeight: (d) => d.count,
  radiusPixels: 20,
  colorRange: DEFAULT_COLOR_RANGE,
  threshold: 0.05,
  intensity: 1,
};

export class DensityHeatmapLayer extends HeatmapLayer<DensityData> {
  static layerName = 'DensityHeatmapLayer';

  constructor(props: DensityHeatmapLayerProps) {
    const mergedProps = {
      ...defaultProps,
      ...props,
      colorRange: props.colorRange || DEFAULT_COLOR_RANGE,
    };
    super(mergedProps as HeatmapLayerProps<DensityData>);
  }
}

export function convertToDensityData(
  densityPoints: DensityPoint[],
  yPosition: number,
  yOffset: number = 0
): DensityData[] {
  return densityPoints.map((point) => ({
    position: [point.position, yPosition + yOffset],
    count: point.count,
  }));
}

export function convertToGenomeWideDensityData(
  genomeDensity: Record<string, DensityPoint[]>,
  chromosomeOrder: string[],
  chromosomeOffsets: Record<string, number>,
  yPosition: number
): DensityData[] {
  const data: DensityData[] = [];

  for (const chromosome of chromosomeOrder) {
    const points = genomeDensity[chromosome];
    const offset = chromosomeOffsets[chromosome] || 0;

    if (points) {
      for (const point of points) {
        data.push({
          position: [offset + point.position, yPosition],
          count: point.count,
        });
      }
    }
  }

  return data;
}
