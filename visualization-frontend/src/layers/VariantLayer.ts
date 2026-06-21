import { ScatterplotLayer, ScatterplotLayerProps } from '@deck.gl/layers';
import { LayerProps, Accessor, Position, Color } from '@deck.gl/core';
import type { Variant } from '@/types';
import { getVariantColor, getVariantRadius } from '@/utils/visualization';

export interface VariantData extends Variant {
  position: [number, number];
}

interface VariantLayerProps extends LayerProps {
  data: VariantData[];
  zoomLevel: number;
  getPosition?: Accessor<VariantData, Position>;
  getFillColor?: Accessor<VariantData, Color>;
  getRadius?: Accessor<VariantData, number>;
  getRadiusUnits?: 'meters' | 'common' | 'pixels';
  radiusScale?: number;
  radiusMinPixels?: number;
  radiusMaxPixels?: number;
  onHover?: (info: { object: VariantData | null; x: number; y: number }) => void;
  onClick?: (info: { object: VariantData | null; x: number; y: number }) => void;
}

const defaultProps: Partial<VariantLayerProps> = {
  getPosition: (d) => d.position,
  getFillColor: (d) => {
    const colorHex = getVariantColor(d);
    return hexToRgbArray(colorHex);
  },
  getRadius: (d) => getVariantRadius(d, 3),
  getRadiusUnits: 'pixels',
  radiusScale: 1,
  radiusMinPixels: 2,
  radiusMaxPixels: 20,
  pickable: true,
  autoHighlight: true,
  highlightColor: [255, 255, 255, 200],
};

function hexToRgbArray(hex: string): Color {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  if (result) {
    return [parseInt(result[1], 16), parseInt(result[2], 16), parseInt(result[3], 16), 255];
  }
  return [255, 255, 255, 255];
}

export class VariantLayer extends ScatterplotLayer<VariantData, VariantLayerProps> {
  static layerName = 'VariantLayer';
  static defaultProps = defaultProps;

  constructor(props: VariantLayerProps) {
    const mergedProps = {
      ...defaultProps,
      ...props,
      getFillColor: props.getFillColor || defaultProps.getFillColor,
      getRadius: props.getRadius || ((d: VariantData) => getVariantRadius(d, props.zoomLevel)),
    };
    super(mergedProps as ScatterplotLayerProps<VariantData>);
  }
}

export function createVariantLayers(
  snpData: VariantData[],
  indelData: VariantData[],
  svData: VariantData[],
  zoomLevel: number,
  onHover: (info: { object: VariantData | null; x: number; y: number }) => void,
  onClick: (info: { object: VariantData | null; x: number; y: number }) => void
): VariantLayer[] {
  const layers: VariantLayer[] = [];

  if (snpData.length > 0) {
    layers.push(
      new VariantLayer({
        id: 'snp-layer',
        data: snpData,
        zoomLevel,
        getRadius: (d) => getVariantRadius(d, zoomLevel),
        onHover,
        onClick,
      })
    );
  }

  if (indelData.length > 0) {
    layers.push(
      new VariantLayer({
        id: 'indel-layer',
        data: indelData,
        zoomLevel,
        getRadius: (d) => getVariantRadius(d, zoomLevel) * 1.2,
        onHover,
        onClick,
      })
    );
  }

  if (svData.length > 0) {
    layers.push(
      new VariantLayer({
        id: 'sv-layer',
        data: svData,
        zoomLevel,
        getRadius: (d) => getVariantRadius(d, zoomLevel) * 1.5,
        onHover,
        onClick,
      })
    );
  }

  return layers;
}
