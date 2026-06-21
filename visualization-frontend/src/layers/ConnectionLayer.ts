import { LineLayer, LineLayerProps } from '@deck.gl/layers';
import { Position, Color } from '@deck.gl/core';
import type { ComparisonVariant } from '@/types';

export interface ConnectionData {
  sourcePosition: Position;
  targetPosition: Position;
  color: Color;
  width: number;
  variant: ComparisonVariant;
}

interface ConnectionLayerProps {
  id?: string;
  data: ConnectionData[];
  getSourcePosition?: (d: ConnectionData) => Position;
  getTargetPosition?: (d: ConnectionData) => Position;
  getColor?: (d: ConnectionData) => Color;
  getWidth?: (d: ConnectionData) => number;
  widthUnits?: 'meters' | 'common' | 'pixels';
  widthScale?: number;
  widthMinPixels?: number;
  widthMaxPixels?: number;
  onHover?: (info: { object: ConnectionData | null }) => void;
  onClick?: (info: { object: ConnectionData | null }) => void;
}

const defaultProps: Partial<ConnectionLayerProps> = {
  id: 'connection-layer',
  getSourcePosition: (d) => d.sourcePosition,
  getTargetPosition: (d) => d.targetPosition,
  getColor: (d) => d.color,
  getWidth: (d) => d.width,
  widthUnits: 'pixels',
  widthScale: 1,
  widthMinPixels: 1,
  widthMaxPixels: 5,
  pickable: true,
};

export class ConnectionLayer extends LineLayer<ConnectionData> {
  static layerName = 'ConnectionLayer';

  constructor(props: ConnectionLayerProps) {
    const mergedProps = {
      ...defaultProps,
      ...props,
    };
    super(mergedProps as LineLayerProps<ConnectionData>);
  }
}

export function createConnectionData(
  comparisonVariants: ComparisonVariant[],
  y1: number,
  y2: number,
  showSomaticOnly: boolean = false
): ConnectionData[] {
  return comparisonVariants
    .filter((v) => {
      if (!v.isShared) return false;
      if (showSomaticOnly && !v.isSomatic) return false;
      return true;
    })
    .map((variant) => {
      const color: Color = variant.isSomatic 
        ? [255, 107, 53, 200]
        : [0, 212, 255, 150];

      return {
        sourcePosition: [variant.position, y1],
        targetPosition: [variant.position, y2],
        color,
        width: variant.isSomatic ? 2 : 1,
        variant,
      };
    });
}

export function createBezierPath(
  start: Position,
  end: Position,
  controlOffset: number = 50
): Position[] {
  const midX = (start[0] + end[0]) / 2;
  const midY = (start[1] + end[1]) / 2 + controlOffset;
  
  const points: Position[] = [];
  const segments = 20;
  
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const x = (1 - t) * (1 - t) * start[0] + 2 * (1 - t) * t * midX + t * t * end[0];
    const y = (1 - t) * (1 - t) * start[1] + 2 * (1 - t) * t * midY + t * t * end[1];
    points.push([x, y]);
  }
  
  return points;
}
