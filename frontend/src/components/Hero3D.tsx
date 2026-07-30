import { Canvas, useFrame } from '@react-three/fiber'
import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { useAppStore } from '../store/useAppStore'

const HOST = new THREE.Vector3(-3, 0, 0)
const SERVER = new THREE.Vector3(0, 0.9, 0)
const NEMOTRON = new THREE.Vector3(3, 0, 0)

const NODES = [
  { position: HOST, color: '#818cf8', label: 'Host (React)' },
  { position: SERVER, color: '#34d399', label: 'MCP Server' },
  { position: NEMOTRON, color: '#f472b6', label: 'Nemotron' },
]

function Node({ position, color }: { position: THREE.Vector3; color: string }) {
  const meshRef = useRef<THREE.Mesh>(null)

  useFrame(({ clock }) => {
    if (!meshRef.current) return
    const t = clock.getElapsedTime()
    const scale = 1 + Math.sin(t * 1.4 + position.x) * 0.08
    meshRef.current.scale.setScalar(scale)
  })

  return (
    <mesh ref={meshRef} position={position}>
      <sphereGeometry args={[0.3, 32, 32]} />
      <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.7} roughness={0.35} />
    </mesh>
  )
}

function Edge({ from, to }: { from: THREE.Vector3; to: THREE.Vector3 }) {
  const points = useRef(new Float32Array([from.x, from.y, from.z, to.x, to.y, to.z]))
  return (
    <line>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[points.current, 3]} />
      </bufferGeometry>
      <lineBasicMaterial color="#4b4f66" transparent opacity={0.6} />
    </line>
  )
}

/** Travels from `from` to `to` and back whenever `pulseKey` changes — the only
 * part of this scene driven by a real backend event rather than idle motion. */
function TravelingPulse({ from, to, pulseKey }: { from: THREE.Vector3; to: THREE.Vector3; pulseKey: number }) {
  const ref = useRef<THREE.Mesh>(null)
  const startedAt = useRef<number | null>(null)
  const DURATION = 1.1

  useEffect(() => {
    if (pulseKey > 0) startedAt.current = performance.now()
  }, [pulseKey])

  useFrame(() => {
    if (!ref.current) return
    if (startedAt.current === null) {
      ref.current.visible = false
      return
    }
    const elapsed = (performance.now() - startedAt.current) / 1000
    const t = elapsed / DURATION
    if (t >= 1) {
      startedAt.current = null
      ref.current.visible = false
      return
    }
    ref.current.visible = true
    // out along the edge, then back — a round trip per pulse
    const p = t < 0.5 ? t * 2 : 2 - t * 2
    ref.current.position.lerpVectors(from, to, p)
  })

  return (
    <mesh ref={ref} visible={false}>
      <sphereGeometry args={[0.09, 16, 16]} />
      <meshBasicMaterial color="#fbbf24" toneMapped={false} />
    </mesh>
  )
}

function Scene() {
  const pulseKey = useAppStore((s) => s.pulseKey)

  return (
    <>
      <ambientLight intensity={0.4} />
      <pointLight position={[0, 3, 4]} intensity={40} color="#818cf8" />

      {NODES.map((n) => (
        <Node key={n.label} position={n.position} color={n.color} />
      ))}

      <Edge from={HOST} to={SERVER} />
      <Edge from={SERVER} to={NEMOTRON} />

      <TravelingPulse from={HOST} to={SERVER} pulseKey={pulseKey} />
    </>
  )
}

export function Hero3D() {
  return (
    <div className="relative h-28 w-full overflow-hidden rounded-2xl border border-white/10">
      <Canvas camera={{ position: [0, 0.6, 6], fov: 45 }}>
        <Scene />
      </Canvas>
      <div className="pointer-events-none absolute inset-x-6 bottom-2 flex justify-between text-[11px] font-medium text-gray-400">
        {NODES.map((n) => (
          <span key={n.label}>{n.label}</span>
        ))}
      </div>
    </div>
  )
}
