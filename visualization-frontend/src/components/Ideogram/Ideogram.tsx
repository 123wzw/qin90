import React, { useEffect, useRef, useCallback } from 'react';
import * as d3 from 'd3';
import { generateCytogeneticBands, getChromosomeSize, scaleToViewport } from '@/utils/genome';
import type { GenomeRange } from '@/types';

interface IdeogramProps {
  chromosome: string;
  currentRange: GenomeRange;
  width: number;
  height: number;
  onRangeChange: (range: GenomeRange) => void;
}

const STAIN_COLORS: Record<string, string> = {
  gneg: '#FFFFFF',
  gpos25: '#C8C8C8',
  gpos50: '#969696',
  gpos75: '#646464',
  gpos100: '#000000',
  acen: '#FF6B35',
  stalk: '#00D4FF',
  gvar: '#9B59B6',
};

export const Ideogram: React.FC<IdeogramProps> = ({
  chromosome,
  currentRange,
  width,
  height,
  onRangeChange,
}) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const isDragging = useRef(false);
  const dragStart = useRef<number | null>(null);
  const selectionStart = useRef<number | null>(null);

  const chrSize = getChromosomeSize(chromosome);
  const bands = generateCytogeneticBands(chromosome);

  const positionToX = useCallback(
    (position: number) => scaleToViewport(position, 0, chrSize, 0, width),
    [chrSize, width]
  );

  useEffect(() => {
    if (!svgRef.current || chrSize === 0) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();

    const padding = 4;
    const chromosomeHeight = height - padding * 2;
    const chromosomeY = padding;
    const chrWidth = width - padding * 2;

    const g = svg.append('g').attr('transform', `translate(${padding}, 0)`);

    const defs = svg.append('defs');
    const gradient = defs
      .append('linearGradient')
      .attr('id', 'chromosome-gradient')
      .attr('x1', '0%')
      .attr('y1', '0%')
      .attr('x2', '0%')
      .attr('y2', '100%');

    gradient.append('stop').attr('offset', '0%').attr('stop-color', '#4A5568');
    gradient.append('stop').attr('offset', '50%').attr('stop-color', '#2D3748');
    gradient.append('stop').attr('offset', '100%').attr('stop-color', '#1A202C');

    g.append('rect')
      .attr('x', 0)
      .attr('y', chromosomeY)
      .attr('width', chrWidth)
      .attr('height', chromosomeHeight)
      .attr('rx', chromosomeHeight / 2)
      .attr('fill', 'url(#chromosome-gradient)')
      .attr('stroke', '#4A5568')
      .attr('stroke-width', 1);

    bands.forEach((band) => {
      const x1 = positionToX(band.start);
      const x2 = positionToX(band.end);
      const bandWidth = Math.max(1, x2 - x1);

      g.append('rect')
        .attr('x', x1)
        .attr('y', chromosomeY + 2)
        .attr('width', bandWidth)
        .attr('height', chromosomeHeight - 4)
        .attr('fill', STAIN_COLORS[band.stain] || '#C8C8C8')
        .attr('opacity', 0.9);
    });

    const viewStartX = positionToX(currentRange.start);
    const viewEndX = positionToX(currentRange.end);
    const viewWidth = viewEndX - viewStartX;

    const viewHighlight = g
      .append('rect')
      .attr('x', viewStartX)
      .attr('y', chromosomeY - 2)
      .attr('width', Math.max(2, viewWidth))
      .attr('height', chromosomeHeight + 4)
      .attr('fill', '#FF6B35')
      .attr('opacity', 0.3)
      .attr('stroke', '#FF6B35')
      .attr('stroke-width', 2)
      .attr('rx', 4)
      .style('cursor', 'move');

    const zoomOutRect = g
      .append('rect')
      .attr('x', 0)
      .attr('y', chromosomeY)
      .attr('width', chrWidth)
      .attr('height', chromosomeHeight)
      .attr('fill', 'transparent')
      .style('cursor', 'crosshair');

    const handleMouseDown = (event: MouseEvent) => {
      const [mouseX] = d3.pointer(event);
      
      if (event.target === viewHighlight.node()) {
        isDragging.current = true;
        dragStart.current = mouseX;
        selectionStart.current = currentRange.start;
      } else {
        const clickPosition = Math.floor(
          scaleToViewport(mouseX, 0, chrWidth, 0, chrSize)
        );
        const rangeWidth = currentRange.end - currentRange.start;
        const newStart = Math.max(0, clickPosition - rangeWidth / 2);
        const newEnd = Math.min(chrSize, newStart + rangeWidth);
        
        onRangeChange({
          chromosome,
          start: Math.floor(newStart),
          end: Math.floor(newEnd),
        });
      }
    };

    const handleMouseMove = (event: MouseEvent) => {
      if (!isDragging.current || dragStart.current === null) return;

      const [mouseX] = d3.pointer(event);
      const deltaX = mouseX - dragStart.current;
      const rangeWidth = currentRange.end - currentRange.start;
      const deltaPosition = (deltaX / chrWidth) * chrSize;

      let newStart = (selectionStart.current || 0) - deltaPosition;
      newStart = Math.max(0, Math.min(chrSize - rangeWidth, newStart));

      onRangeChange({
        chromosome,
        start: Math.floor(newStart),
        end: Math.floor(newStart + rangeWidth),
      });
    };

    const handleMouseUp = () => {
      isDragging.current = false;
      dragStart.current = null;
      selectionStart.current = null;
    };

    const handleWheel = (event: WheelEvent) => {
      event.preventDefault();
      const [mouseX] = d3.pointer(event);
      const centerPosition = scaleToViewport(mouseX, 0, chrWidth, 0, chrSize);
      
      const factor = event.deltaY > 0 ? 0.8 : 1.25;
      const currentWidth = currentRange.end - currentRange.start;
      const newWidth = currentWidth / factor;
      
      const newStart = Math.max(0, centerPosition - newWidth / 2);
      const newEnd = Math.min(chrSize, newStart + newWidth);
      
      onRangeChange({
        chromosome,
        start: Math.floor(newStart),
        end: Math.floor(newEnd),
      });
    };

    zoomOutRect.on('mousedown', handleMouseDown);
    viewHighlight.on('mousedown', handleMouseDown);
    svg.on('mousemove', handleMouseMove);
    svg.on('mouseup', handleMouseUp);
    svg.on('mouseleave', handleMouseUp);
    svg.on('wheel', handleWheel, { passive: false });

    return () => {
      svg.on('mousemove', null);
      svg.on('mouseup', null);
      svg.on('mouseleave', null);
      svg.on('wheel', null);
    };
  }, [chromosome, currentRange, width, height, chrSize, positionToX, onRangeChange]);

  return (
    <div className="relative">
      <svg
        ref={svgRef}
        width={width}
        height={height}
        className="block"
      />
      <div className="absolute bottom-0 left-0 right-0 flex justify-between px-2 text-xs text-gray-400">
        <span>0</span>
        <span className="font-mono">{chromosome}</span>
        <span>{(chrSize / 1e6).toFixed(0)} Mb</span>
      </div>
    </div>
  );
};
