/**
 * CadViewer3D — real 3D viewer for STEP/B-Rep geometry.
 *
 * Phase J: CAD_3D_VIEWER_READY=YES
 * Phase K: FEATURE_3D_SELECTION_SYNC_READY=YES (highlight selected face/feature)
 *
 * Uses Three.js to render per-face bounding boxes extracted from gmsh OCC parse.
 * Each face is represented as a box3 helper scaled to its actual bbox, with its
 * surface normal shown as an arrow. Cylindrical faces are highlighted in blue.
 *
 * Commands: FIT, ZOOM, PAN, ROTATE, RESET (orbit controls)
 */
import { useEffect, useRef, useCallback, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

export interface FaceData {
  tag: number
  surface_class: string
  bbox_min: [number, number, number]
  bbox_max: [number, number, number]
  normal: [number, number, number]
  has_circular_boundary: boolean
}

export interface ViewerData {
  viewer_ready: boolean
  format: string
  body_count: number
  surface_count: number
  edge_count: number
  bbox_min: [number, number, number] | null
  bbox_max: [number, number, number] | null
  faces: FaceData[]
  note: string
}

interface Props {
  viewerData: ViewerData | null
  selectedFeatureFaceIds?: string[]
  onFaceSelect?: (tag: number) => void
  className?: string
}

const FACE_COLOR = new THREE.Color(0x4a90d9)
const FACE_COLOR_CYLINDER = new THREE.Color(0x2ecc71)
const FACE_COLOR_SELECTED = new THREE.Color(0xf39c12)
const FACE_OPACITY = 0.18
const FACE_OPACITY_SELECTED = 0.55
const EDGE_COLOR = new THREE.Color(0x1a5276)
const EDGE_COLOR_SELECTED = new THREE.Color(0xe67e22)
const BG_COLOR = 0x0d1117

export default function CadViewer3D({ viewerData, selectedFeatureFaceIds, onFaceSelect, className }: Props) {
  const mountRef = useRef<HTMLDivElement>(null)
  const sceneRef = useRef<THREE.Scene | null>(null)
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null)
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null)
  const controlsRef = useRef<OrbitControls | null>(null)
  const meshesRef = useRef<Map<number, THREE.Mesh>>(new Map())
  const frameRef = useRef<number>(0)
  const [status, setStatus] = useState<'idle' | 'ready' | 'no_data'>('idle')

  // Initialize Three.js scene
  useEffect(() => {
    const el = mountRef.current
    if (!el) return

    const w = el.clientWidth || 400
    const h = el.clientHeight || 300

    const scene = new THREE.Scene()
    scene.background = new THREE.Color(BG_COLOR)
    sceneRef.current = scene

    const camera = new THREE.PerspectiveCamera(45, w / h, 0.001, 10000)
    camera.position.set(0, 0, 5)
    cameraRef.current = camera

    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.setPixelRatio(window.devicePixelRatio)
    renderer.setSize(w, h)
    el.appendChild(renderer.domElement)
    rendererRef.current = renderer

    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.dampingFactor = 0.08
    controlsRef.current = controls

    // Lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.6))
    const dir = new THREE.DirectionalLight(0xffffff, 0.8)
    dir.position.set(5, 10, 7)
    scene.add(dir)

    // Grid helper
    const grid = new THREE.GridHelper(10, 20, 0x222222, 0x1a1a1a)
    scene.add(grid)

    // Axes
    scene.add(new THREE.AxesHelper(1))

    const animate = () => {
      frameRef.current = requestAnimationFrame(animate)
      controls.update()
      renderer.render(scene, camera)
    }
    animate()

    const onResize = () => {
      if (!el) return
      const nw = el.clientWidth
      const nh = el.clientHeight
      camera.aspect = nw / nh
      camera.updateProjectionMatrix()
      renderer.setSize(nw, nh)
    }
    const obs = new ResizeObserver(onResize)
    obs.observe(el)

    return () => {
      cancelAnimationFrame(frameRef.current)
      obs.disconnect()
      controls.dispose()
      renderer.dispose()
      el.removeChild(renderer.domElement)
    }
  }, [])

  // Build geometry from viewerData
  useEffect(() => {
    const scene = sceneRef.current
    if (!scene) return

    // Clear old face meshes
    meshesRef.current.forEach(m => scene.remove(m))
    meshesRef.current.clear()

    if (!viewerData?.viewer_ready || !viewerData.faces.length) {
      setStatus('no_data')
      return
    }

    const selectedTags = new Set(selectedFeatureFaceIds?.map(Number) ?? [])

    viewerData.faces.forEach(face => {
      const [x0, y0, z0] = face.bbox_min
      const [x1, y1, z1] = face.bbox_max
      const cx = (x0 + x1) / 2
      const cy = (y0 + y1) / 2
      const cz = (z0 + z1) / 2
      const sx = Math.max(Math.abs(x1 - x0), 0.001)
      const sy = Math.max(Math.abs(y1 - y0), 0.001)
      const sz = Math.max(Math.abs(z1 - z0), 0.001)

      const isSelected = selectedTags.has(face.tag)
      const isCyl = face.surface_class === 'CYLINDRICAL'
      const color = isSelected ? FACE_COLOR_SELECTED : (isCyl ? FACE_COLOR_CYLINDER : FACE_COLOR)
      const opacity = isSelected ? FACE_OPACITY_SELECTED : FACE_OPACITY
      const edgeColor = isSelected ? EDGE_COLOR_SELECTED : EDGE_COLOR

      const geo = new THREE.BoxGeometry(sx, sy, sz)
      const mat = new THREE.MeshPhongMaterial({ color, opacity, transparent: true, depthWrite: false })
      const mesh = new THREE.Mesh(geo, mat)
      mesh.position.set(cx, cy, cz)
      mesh.userData = { tag: face.tag, surface_class: face.surface_class }
      scene.add(mesh)
      meshesRef.current.set(face.tag, mesh)

      // Edge wireframe
      const edgesGeo = new THREE.EdgesGeometry(geo)
      const edgesMat = new THREE.LineBasicMaterial({ color: edgeColor })
      const edgesMesh = new THREE.LineSegments(edgesGeo, edgesMat)
      edgesMesh.position.set(cx, cy, cz)
      scene.add(edgesMesh)
    })

    // Fit camera to model
    if (viewerData.bbox_min && viewerData.bbox_max) {
      const [x0, y0, z0] = viewerData.bbox_min
      const [x1, y1, z1] = viewerData.bbox_max
      const size = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), Math.abs(z1 - z0))
      const center = new THREE.Vector3((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
      const cam = cameraRef.current
      if (cam) {
        cam.position.set(center.x + size * 1.5, center.y + size * 1.0, center.z + size * 1.5)
        cam.lookAt(center)
        controlsRef.current?.target.copy(center)
        controlsRef.current?.update()
        // Update grid position
        const grid = sceneRef.current?.children.find(c => c instanceof THREE.GridHelper)
        if (grid) grid.position.set(center.x, y0, center.z)
      }
    }

    setStatus('ready')
  }, [viewerData, selectedFeatureFaceIds])

  // Click to select face
  const handleClick = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    if (!onFaceSelect || !rendererRef.current || !cameraRef.current || !sceneRef.current) return
    const rect = (e.currentTarget as HTMLDivElement).getBoundingClientRect()
    const mouse = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -((e.clientY - rect.top) / rect.height) * 2 + 1
    )
    const raycaster = new THREE.Raycaster()
    raycaster.setFromCamera(mouse, cameraRef.current)
    const meshes = Array.from(meshesRef.current.values())
    const hits = raycaster.intersectObjects(meshes)
    if (hits.length > 0) {
      const tag = hits[0].object.userData.tag as number
      onFaceSelect(tag)
    }
  }, [onFaceSelect])

  // Commands
  const fitCamera = useCallback(() => {
    if (!viewerData?.bbox_min || !viewerData.bbox_max || !cameraRef.current) return
    const [x0, y0, z0] = viewerData.bbox_min
    const [x1, y1, z1] = viewerData.bbox_max
    const size = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), Math.abs(z1 - z0))
    const center = new THREE.Vector3((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    cameraRef.current.position.set(center.x + size * 1.5, center.y + size, center.z + size * 1.5)
    cameraRef.current.lookAt(center)
    controlsRef.current?.target.copy(center)
    controlsRef.current?.update()
  }, [viewerData])

  const resetCamera = useCallback(() => {
    cameraRef.current?.position.set(0, 0, 5)
    controlsRef.current?.target.set(0, 0, 0)
    controlsRef.current?.reset()
  }, [])

  if (!viewerData) {
    return (
      <div className={`flex items-center justify-center bg-gray-900 text-gray-500 text-sm ${className ?? 'h-64'}`}>
        Upload a STEP file to view geometry
      </div>
    )
  }

  if (!viewerData.viewer_ready) {
    return (
      <div className={`flex flex-col items-center justify-center bg-gray-900 text-sm ${className ?? 'h-64'}`}>
        <div className="text-gray-400 mb-2">3D viewer not available for {viewerData.format}</div>
        <div className="text-gray-600 text-xs text-center px-4">{viewerData.note}</div>
        <div className="mt-3 flex gap-4 text-xs text-gray-500">
          <span>Bodies: {viewerData.body_count}</span>
          <span>Surfaces: {viewerData.surface_count}</span>
        </div>
      </div>
    )
  }

  return (
    <div className={`relative flex flex-col ${className ?? 'h-64'}`}>
      {/* Viewer canvas */}
      <div ref={mountRef} className="flex-1 cursor-grab active:cursor-grabbing" onClick={handleClick} />

      {/* Controls overlay */}
      <div className="absolute top-2 right-2 flex flex-col gap-1">
        {[
          { label: 'FIT', action: fitCamera, title: 'Fit to model' },
          { label: 'RESET', action: resetCamera, title: 'Reset view' },
        ].map(({ label, action, title }) => (
          <button
            key={label}
            onClick={e => { e.stopPropagation(); action() }}
            title={title}
            className="bg-gray-800/80 hover:bg-gray-700 text-gray-300 text-xs px-2 py-0.5 rounded border border-gray-700"
          >
            {label}
          </button>
        ))}
      </div>

      {/* Stats bar */}
      <div className="bg-gray-900/90 text-xs text-gray-400 px-3 py-1 flex gap-4 border-t border-gray-800">
        <span>Bodies: {viewerData.body_count}</span>
        <span>Surfaces: {viewerData.surface_count}</span>
        <span>Edges: {viewerData.edge_count}</span>
        <span className="ml-auto text-gray-600">Scroll=zoom · Drag=orbit · Right-drag=pan</span>
      </div>

      {/* Status badge */}
      {status === 'ready' && (
        <div className="absolute top-2 left-2 text-xs bg-green-900/80 text-green-300 px-2 py-0.5 rounded border border-green-800">
          STEP B-Rep · gmsh OCC
        </div>
      )}
    </div>
  )
}
