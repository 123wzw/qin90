import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react';
import * as THREE from 'three';
import type {
  HiCStructureResponse,
  HiCTimeSeriesResponse,
  HiCNode,
  HiCEdge,
  VirtualSliceResponse,
} from '@/types/analysis';
import { CHROMATIN_COLORS } from '@/types/analysis';
import { apiClient } from '@/api/client';

interface GenomeStructure3DProps {
  data: HiCStructureResponse;
  timeSeriesData?: HiCTimeSeriesResponse;
  width?: number;
  height?: number;
  onNodeSelect?: (nodeId: string | number) => void;
  onSliceResult?: (result: VirtualSliceResponse) => void;
}

export const GenomeStructure3D: React.FC<GenomeStructure3DProps> = ({
  data,
  timeSeriesData,
  width = 800,
  height = 600,
  onNodeSelect,
  onSliceResult,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const nodesGroupRef = useRef<THREE.Group | null>(null);
  const edgesGroupRef = useRef<THREE.Group | null>(null);
  const slicePlaneRef = useRef<THREE.Mesh | null>(null);
  const raycasterRef = useRef<THREE.Raycaster>(new THREE.Raycaster());
  const mouseRef = useRef<THREE.Vector2>(new THREE.Vector2());
  const animationFrameRef = useRef<number>(0);
  const isDraggingRef = useRef(false);
  const lastMouseRef = useRef({ x: 0, y: 0 });
  const rotationRef = useRef({ x: 0, y: 0 });
  const distanceRef = useRef(100);
  const nodeMeshesRef = useRef<THREE.Mesh[]>([]);
  const nodeDataRef = useRef<HiCNode[]>([]);
  const currentTimepointRef = useRef(0);
  const isPlayingRef = useRef(false);

  const [hoveredNode, setHoveredNode] = useState<HiCNode | null>(null);
  const [selectedNode, setSelectedNode] = useState<number | null>(null);
  const [showSlice, setShowSlice] = useState(false);
  const [sliceNormal, setSliceNormal] = useState({ x: 0, y: 0, z: 1 });
  const [sliceOffset, setSliceOffset] = useState(0);
  const [sliceThickness, setSliceThickness] = useState(0.5);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTimepoint, setCurrentTimepoint] = useState(0);
  const [animationSpeed, setAnimationSpeed] = useState(1);

  const chromatinStates = useMemo(() => {
    const states = new Set<string>();
    data.nodes?.forEach((node) => {
      const state = node.chromatin_state || 'default';
      states.add(state);
    });
    return Array.from(states);
  }, [data]);

  const getNodePosition = useCallback((node: HiCNode): THREE.Vector3 => {
    if (node.position && node.position.length >= 3) {
      return new THREE.Vector3(node.position[0], node.position[1], node.position[2]);
    }
    return new THREE.Vector3(node.x || 0, node.y || 0, node.z || 0);
  }, []);

  const getNodeColor = useCallback((node: HiCNode): string => {
    if (node.color) return node.color;
    const state = node.chromatin_state || 'default';
    return CHROMATIN_COLORS[state] || CHROMATIN_COLORS.default;
  }, []);

  const createNodeMesh = useCallback((node: HiCNode, scale: number): THREE.Mesh => {
    const geometry = new THREE.SphereGeometry(0.5 * scale, 8, 8);
    const color = getNodeColor(node);
    const material = new THREE.MeshPhongMaterial({
      color: new THREE.Color(color),
      emissive: new THREE.Color(color).multiplyScalar(0.2),
      shininess: 30,
      transparent: true,
      opacity: 0.9,
    });
    const mesh = new THREE.Mesh(geometry, material);
    const pos = getNodePosition(node);
    mesh.position.copy(pos);
    mesh.userData = { nodeId: node.id, node };
    return mesh;
  }, [getNodePosition, getNodeColor]);

  const createEdgeMesh = useCallback(
    (edge: HiCEdge, nodes: HiCNode[], scale: number): THREE.Line => {
      const sourceNode = nodes.find((n) => n.id === edge.source);
      const targetNode = nodes.find((n) => n.id === edge.target);
      if (!sourceNode || !targetNode) {
        return new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial());
      }

      const start = getNodePosition(sourceNode);
      const end = getNodePosition(targetNode);

      const geometry = new THREE.BufferGeometry().setFromPoints([start, end]);
      const weight = Math.min(edge.weight, 1.0);
      const material = new THREE.LineBasicMaterial({
        color: new THREE.Color().setHSL(0.6, 0.5, 0.5 + weight * 0.3),
        transparent: true,
        opacity: Math.max(0.05, weight * 0.4),
      });

      const line = new THREE.Line(geometry, material);
      return line;
    },
    [getNodePosition]
  );

  const initScene = useCallback(() => {
    if (!containerRef.current) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0a0a1a);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(
      60,
      containerRef.current.clientWidth / containerRef.current.clientHeight,
      0.1,
      5000
    );
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(containerRef.current.clientWidth, containerRef.current.clientHeight);
    renderer.setPixelRatio(window.devicePixelRatio);
    containerRef.current.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const ambientLight = new THREE.AmbientLight(0xffffff, 0.4);
    scene.add(ambientLight);

    const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
    directionalLight.position.set(100, 100, 100);
    scene.add(directionalLight);

    const pointLight = new THREE.PointLight(0x4a9eff, 0.5, 500);
    pointLight.position.set(-50, -50, 50);
    scene.add(pointLight);

    const nodesGroup = new THREE.Group();
    scene.add(nodesGroup);
    nodesGroupRef.current = nodesGroup;

    const edgesGroup = new THREE.Group();
    scene.add(edgesGroup);
    edgesGroupRef.current = edgesGroup;

    const axesHelper = new THREE.AxesHelper(5);
    scene.add(axesHelper);
  }, []);

  const updateCamera = useCallback(() => {
    if (!cameraRef.current) return;
    const camera = cameraRef.current;
    const distance = distanceRef.current;
    const rotX = rotationRef.current.x;
    const rotY = rotationRef.current.y;

    camera.position.x = distance * Math.sin(rotY) * Math.cos(rotX);
    camera.position.y = distance * Math.sin(rotX);
    camera.position.z = distance * Math.cos(rotY) * Math.cos(rotX);
    camera.lookAt(0, 0, 0);
  }, []);

  const buildStructure = useCallback(() => {
    if (!sceneRef.current || !nodesGroupRef.current || !edgesGroupRef.current) return;

    const nodesGroup = nodesGroupRef.current;
    const edgesGroup = edgesGroupRef.current;

    while (nodesGroup.children.length > 0) {
      const child = nodesGroup.children[0];
      if (child instanceof THREE.Mesh) {
        child.geometry.dispose();
        if (Array.isArray(child.material)) {
          child.material.forEach((m) => m.dispose());
        } else {
          child.material.dispose();
        }
      }
      nodesGroup.remove(child);
    }

    while (edgesGroup.children.length > 0) {
      const child = edgesGroup.children[0];
      if (child instanceof THREE.Line) {
        child.geometry.dispose();
        if (child.material instanceof THREE.Material) {
          child.material.dispose();
        }
      }
      edgesGroup.remove(child);
    }

    const nodes = data.nodes || [];
    const edges = data.edges || [];

    if (nodes.length === 0) return;

    const positions = nodes.map((n) => getNodePosition(n));
    const bbox = new THREE.Box3();
    positions.forEach((p) => bbox.expandByPoint(p));
    const center = new THREE.Vector3();
    bbox.getCenter(center);
    const size = new THREE.Vector3();
    bbox.getSize(size);
    const maxDim = Math.max(size.x, size.y, size.z) || 1;
    const scale = 30 / maxDim;

    nodes.forEach((node) => {
      const mesh = createNodeMesh(node, scale);
      mesh.position.sub(center).multiplyScalar(scale);
      nodesGroup.add(mesh);
    });

    nodeMeshesRef.current = nodesGroup.children.filter(
      (c) => c instanceof THREE.Mesh
    ) as THREE.Mesh[];
    nodeDataRef.current = nodes;

    edges.forEach((edge) => {
      if (edge.weight > 0.01) {
        const line = createEdgeMesh(edge, nodes, scale);
        line.position.sub(center.clone().multiplyScalar(scale));
        line.scale.setScalar(scale);
        edgesGroup.add(line);
      }
    });

    distanceRef.current = 80;
    updateCamera();
  }, [data, createNodeMesh, createEdgeMesh, getNodePosition, updateCamera]);

  const updateSlicePlane = useCallback(() => {
    if (!sceneRef.current || !nodesGroupRef.current) return;

    if (slicePlaneRef.current) {
      sceneRef.current.remove(slicePlaneRef.current);
      slicePlaneRef.current.geometry.dispose();
      (slicePlaneRef.current.material as THREE.Material).dispose();
      slicePlaneRef.current = null;
    }

    if (!showSlice) {
      nodeMeshesRef.current.forEach((mesh) => {
        if (mesh.material instanceof THREE.MeshPhongMaterial) {
          mesh.material.opacity = 0.9;
        }
      });
      return;
    }

    const planeSize = 80;
    const geometry = new THREE.PlaneGeometry(planeSize, planeSize);
    const material = new THREE.MeshBasicMaterial({
      color: 0x00d4ff,
      transparent: true,
      opacity: 0.2,
      side: THREE.DoubleSide,
    });
    const plane = new THREE.Mesh(geometry, material);

    const normal = new THREE.Vector3(sliceNormal.x, sliceNormal.y, sliceNormal.z).normalize();
    const quaternion = new THREE.Quaternion();
    quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), normal);
    plane.quaternion.copy(quaternion);
    plane.position.copy(normal.clone().multiplyScalar(sliceOffset));

    sceneRef.current.add(plane);
    slicePlaneRef.current = plane;

    nodeMeshesRef.current.forEach((mesh, index) => {
      const pos = mesh.position.clone();
      const dist = pos.dot(normal) - sliceOffset;
      const inSlice = Math.abs(dist) <= sliceThickness;

      if (mesh.material instanceof THREE.MeshPhongMaterial) {
        if (inSlice) {
          mesh.material.opacity = 1.0;
          mesh.material.emissiveIntensity = 0.5;
        } else {
          mesh.material.opacity = 0.2;
          mesh.material.emissiveIntensity = 0.1;
        }
      }
    });
  }, [showSlice, sliceNormal, sliceOffset, sliceThickness]);

  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    isDraggingRef.current = true;
    lastMouseRef.current = { x: e.clientX, y: e.clientY };
  }, []);

  const handleMouseMove = useCallback(
    (e: React.MouseEvent) => {
      if (!containerRef.current || !cameraRef.current) return;

      const rect = containerRef.current.getBoundingClientRect();
      mouseRef.current.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouseRef.current.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      if (isDraggingRef.current) {
        const deltaX = e.clientX - lastMouseRef.current.x;
        const deltaY = e.clientY - lastMouseRef.current.y;
        rotationRef.current.y += deltaX * 0.01;
        rotationRef.current.x = Math.max(
          -Math.PI / 2 + 0.01,
          Math.min(Math.PI / 2 - 0.01, rotationRef.current.x + deltaY * 0.01)
        );
        lastMouseRef.current = { x: e.clientX, y: e.clientY };
        updateCamera();
      }

      if (raycasterRef.current && cameraRef.current && nodeMeshesRef.current.length > 0) {
        raycasterRef.current.setFromCamera(mouseRef.current, cameraRef.current);
        const intersects = raycasterRef.current.intersectObjects(nodeMeshesRef.current);
        if (intersects.length > 0) {
          const node = intersects[0].object.userData.node as HiCNode;
          setHoveredNode(node);
        } else {
          setHoveredNode(null);
        }
      }
    },
    [updateCamera]
  );

  const handleMouseUp = useCallback(() => {
    isDraggingRef.current = false;
  }, []);

  const handleWheel = useCallback((e: React.WheelEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const zoomSpeed = 0.005;
    distanceRef.current = Math.max(10, Math.min(500, distanceRef.current * (1 + e.deltaY * zoomSpeed)));
  }, []);

  const handleClick = useCallback(() => {
    if (hoveredNode && onNodeSelect) {
      setSelectedNode(hoveredNode.id);
      onNodeSelect(hoveredNode.id);
    }
  }, [hoveredNode, onNodeSelect]);

  const computeSlice = useCallback(async () => {
    if (!data || !onSliceResult) return;
    try {
      const result = await apiClient.computeVirtualSlice({
        structure: data,
        plane_normal: [sliceNormal.x, sliceNormal.y, sliceNormal.z],
        plane_offset: sliceOffset,
        thickness: sliceThickness,
      });
      onSliceResult(result);
    } catch (err) {
      console.error('Failed to compute virtual slice:', err);
    }
  }, [data, sliceNormal, sliceOffset, sliceThickness, onSliceResult]);

  const updateTimepoint = useCallback(
    (timepointIndex: number) => {
      if (!timeSeriesData || !timeSeriesData.timepoints || !nodesGroupRef.current) return;

      const tp = timeSeriesData.timepoints[timepointIndex];
      if (!tp || !tp.nodes) return;

      const positions = tp.nodes.map((n) => getNodePosition(n));
      const bbox = new THREE.Box3();
      positions.forEach((p) => bbox.expandByPoint(p));
      const center = new THREE.Vector3();
      bbox.getCenter(center);
      const size = new THREE.Vector3();
      bbox.getSize(size);
      const maxDim = Math.max(size.x, size.y, size.z) || 1;
      const scale = 30 / maxDim;

      tp.nodes.forEach((node, i) => {
        if (i < nodeMeshesRef.current.length) {
          const mesh = nodeMeshesRef.current[i];
          const pos = getNodePosition(node);
          mesh.position.copy(pos.clone().sub(center).multiplyScalar(scale));
        }
      });
    },
    [timeSeriesData, getNodePosition]
  );

  const togglePlay = useCallback(() => {
    setIsPlaying((prev) => {
      const next = !prev;
      isPlayingRef.current = next;
      return next;
    });
  }, []);

  useEffect(() => {
    if (!timeSeriesData || !isPlaying) return;

    let frame = 0;
    const totalFrames = timeSeriesData.timepoints?.length || 0;
    if (totalFrames === 0) return;

    const animate = () => {
      if (!isPlayingRef.current) return;
      frame = (frame + animationSpeed * 0.05) % totalFrames;
      const idx = Math.floor(frame);
      setCurrentTimepoint(idx);
      currentTimepointRef.current = idx;
      updateTimepoint(idx);
      animationFrameRef.current = requestAnimationFrame(animate);
    };

    animationFrameRef.current = requestAnimationFrame(animate);

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [timeSeriesData, isPlaying, animationSpeed, updateTimepoint]);

  useEffect(() => {
    initScene();

    return () => {
      if (rendererRef.current && containerRef.current) {
        containerRef.current.removeChild(rendererRef.current.domElement);
        rendererRef.current.dispose();
      }
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [initScene]);

  useEffect(() => {
    buildStructure();
  }, [buildStructure]);

  useEffect(() => {
    updateSlicePlane();
    if (showSlice && onSliceResult) {
      computeSlice();
    }
  }, [updateSlicePlane, showSlice, sliceNormal, sliceOffset, sliceThickness]);

  useEffect(() => {
    if (!rendererRef.current || !sceneRef.current || !cameraRef.current) return;

    const renderer = rendererRef.current;
    const scene = sceneRef.current;
    const camera = cameraRef.current;

    const renderLoop = () => {
      renderer.render(scene, camera);
      animationFrameRef.current = requestAnimationFrame(renderLoop);
    };

    renderLoop();

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, []);

  useEffect(() => {
    const handleResize = () => {
      if (!containerRef.current || !rendererRef.current || !cameraRef.current) return;
      const width = containerRef.current.clientWidth;
      const height = containerRef.current.clientHeight;
      rendererRef.current.setSize(width, height);
      cameraRef.current.aspect = width / height;
      cameraRef.current.updateProjectionMatrix();
    };

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  return (
    <div className="card overflow-hidden">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-100">3D Genome Structure</h3>
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <span>{data.nodes?.length || 0} regions</span>
          <span>•</span>
          <span>{data.edges?.length || 0} contacts</span>
        </div>
      </div>

      <div className="flex gap-4">
        <div
          ref={containerRef}
          className="relative flex-1 rounded-lg overflow-hidden cursor-grab active:cursor-grabbing"
          style={{ height: `${height}px` }}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseUp}
          onWheel={handleWheel}
          onClick={handleClick}
        >
          {hoveredNode && (
            <div className="absolute top-4 left-4 bg-deep-space bg-opacity-90 border border-deep-sea rounded-lg p-3 text-xs z-10 pointer-events-none">
              <div className="text-cyber-teal font-bold mb-1">
                {hoveredNode.region?.chromosome || hoveredNode.chrom || 'chr?'}:
                {hoveredNode.region?.start || hoveredNode.start || '?'}-
                {hoveredNode.region?.end || hoveredNode.end || '?'}
              </div>
              <div className="text-gray-400">
                State: {hoveredNode.chromatin_state || 'unknown'}
              </div>
              {hoveredNode.region?.gene && (
                <div className="text-molecule-orange">Gene: {hoveredNode.region.gene}</div>
              )}
            </div>
          )}
        </div>

        <div className="w-56 space-y-4">
          <div className="bg-deep-sea bg-opacity-40 rounded-lg p-3">
            <div className="text-xs font-semibold text-gray-300 mb-2">Chromatin States</div>
            <div className="space-y-1">
              {chromatinStates.map((state) => (
                <div key={state} className="flex items-center gap-2 text-xs">
                  <div
                    className="w-3 h-3 rounded-full"
                    style={{ backgroundColor: CHROMATIN_COLORS[state] || '#9CA3AF' }}
                  ></div>
                  <span className="text-gray-400">{state}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-deep-sea bg-opacity-40 rounded-lg p-3">
            <div className="flex items-center justify-between mb-2">
              <div className="text-xs font-semibold text-gray-300">Virtual Slice</div>
              <button
                onClick={() => setShowSlice(!showSlice)}
                className={`text-xs px-2 py-0.5 rounded transition-colors ${
                  showSlice ? 'bg-cyber-teal text-deep-space' : 'bg-deep-space text-gray-400'
                }`}
              >
                {showSlice ? 'ON' : 'OFF'}
              </button>
            </div>
            {showSlice && (
              <div className="space-y-2">
                <div>
                  <div className="text-xs text-gray-500 mb-1">Normal X: {sliceNormal.x.toFixed(2)}</div>
                  <input
                    type="range"
                    min="-1"
                    max="1"
                    step="0.1"
                    value={sliceNormal.x}
                    onChange={(e) => setSliceNormal((p) => ({ ...p, x: parseFloat(e.target.value) }))}
                    className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
                  />
                </div>
                <div>
                  <div className="text-xs text-gray-500 mb-1">Normal Y: {sliceNormal.y.toFixed(2)}</div>
                  <input
                    type="range"
                    min="-1"
                    max="1"
                    step="0.1"
                    value={sliceNormal.y}
                    onChange={(e) => setSliceNormal((p) => ({ ...p, y: parseFloat(e.target.value) }))}
                    className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
                  />
                </div>
                <div>
                  <div className="text-xs text-gray-500 mb-1">Normal Z: {sliceNormal.z.toFixed(2)}</div>
                  <input
                    type="range"
                    min="-1"
                    max="1"
                    step="0.1"
                    value={sliceNormal.z}
                    onChange={(e) => setSliceNormal((p) => ({ ...p, z: parseFloat(e.target.value) }))}
                    className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
                  />
                </div>
                <div>
                  <div className="text-xs text-gray-500 mb-1">Offset: {sliceOffset.toFixed(1)}</div>
                  <input
                    type="range"
                    min="-50"
                    max="50"
                    step="1"
                    value={sliceOffset}
                    onChange={(e) => setSliceOffset(parseFloat(e.target.value))}
                    className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
                  />
                </div>
                <div>
                  <div className="text-xs text-gray-500 mb-1">Thickness: {sliceThickness.toFixed(1)}</div>
                  <input
                    type="range"
                    min="0.1"
                    max="10"
                    step="0.1"
                    value={sliceThickness}
                    onChange={(e) => setSliceThickness(parseFloat(e.target.value))}
                    className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
                  />
                </div>
              </div>
            )}
          </div>

          {timeSeriesData && timeSeriesData.timepoints && timeSeriesData.timepoints.length > 1 && (
            <div className="bg-deep-sea bg-opacity-40 rounded-lg p-3">
              <div className="text-xs font-semibold text-gray-300 mb-2">Time Series</div>
              <div className="flex items-center gap-2 mb-2">
                <button
                  onClick={togglePlay}
                  className="flex-1 btn-primary text-xs py-1"
                >
                  {isPlaying ? '⏸ Pause' : '▶ Play'}
                </button>
              </div>
              <div className="text-xs text-gray-500 mb-1">
                Frame: {currentTimepoint + 1} / {timeSeriesData.timepoints.length}
              </div>
              <input
                type="range"
                min={0}
                max={timeSeriesData.timepoints.length - 1}
                step={1}
                value={currentTimepoint}
                onChange={(e) => {
                  const val = parseInt(e.target.value);
                  setCurrentTimepoint(val);
                  updateTimepoint(val);
                }}
                className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
              />
              <div className="mt-2">
                <div className="text-xs text-gray-500 mb-1">Speed: {animationSpeed.toFixed(1)}x</div>
                <input
                  type="range"
                  min="0.1"
                  max="3"
                  step="0.1"
                  value={animationSpeed}
                  onChange={(e) => setAnimationSpeed(parseFloat(e.target.value))}
                  className="w-full h-1 bg-deep-space rounded appearance-none cursor-pointer"
                />
              </div>
            </div>
          )}

          <div className="text-xs text-gray-500 space-y-1">
            <p>🖱️ Drag to rotate</p>
            <p>🔍 Scroll to zoom</p>
            <p>👆 Click node to select</p>
          </div>
        </div>
      </div>
    </div>
  );
};
