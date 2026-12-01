/**
 * Cảnh 3D nhẹ cho Rùa Bảo ở trang chưa đăng nhập (Tuần 8 UI).
 * - Một Canvas duy nhất, frameloop="demand", dpr ≤ 1.25, không đổ bóng thật (đĩa mờ dưới chân), vật liệu toon/flat.
 * - Giới hạn ~30 FPS, tạm dừng khi tab ẩn / ngoài khung nhìn / rảnh > 3 s, bộ điều tiết hạ bậc → rơi về 2D tĩnh.
 * - Khi unmount: dispose toàn bộ geometry, material, renderer và gọi forceContextLoss().
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'
import { blinkScheduler } from '../../lib/mascot'
import {
  BOUNCE_MS,
  BREATHE_AMPLITUDE,
  BREATHE_PERIOD_S,
  CHEER_MS,
  clampGaze,
  COVER_TRANSITION_MS,
  disposeSceneResources,
  IDLE_DRAW_PAUSE_MS,
  initialGovernorState,
  lerp,
  QUALITY_TIERS,
  SHAKE_MS,
  stepGovernor,
  WAVE_MS,
  type GovernorState,
  type Pose3D,
} from '../../lib/mascot3d'
import { MASCOT } from '../../styles/tokens'
import { createTurtleGeometries } from './turtleGeometry'

export interface LoginSceneProps {
  pose: Pose3D
  poseKey: number
  isTyping: boolean
  coarsePointer: boolean
  seed?: number
  onTap?: () => void
  onFallback2d: () => void
}

interface RigProps {
  pose: Pose3D
  poseKey: number
  isTyping: boolean
  gazeEnabled: boolean
  targetFps: number
  visible: boolean
  seed: number
  onSampleFps: (fps: number) => void
  onFallback2d: () => void
}

function TurtleRig({ pose, poseKey, isTyping, gazeEnabled, targetFps, visible, seed, onSampleFps, onFallback2d }: RigProps) {
  const { gl, scene, invalidate } = useThree()
  const rootRef = useRef<THREE.Group>(null)
  const bodyRef = useRef<THREE.Group>(null)
  const headRef = useRef<THREE.Group>(null)
  const eyesRef = useRef<THREE.Group>(null)
  const leftArmRef = useRef<THREE.Mesh>(null)
  const rightArmRef = useRef<THREE.Mesh>(null)

  const geo = useMemo(() => createTurtleGeometries(), [])
  const mats = useMemo(() => {
    const skin = new THREE.MeshStandardMaterial({ color: MASCOT.skin, roughness: 0.72, metalness: 0.02 })
    const shell = new THREE.MeshStandardMaterial({ color: MASCOT.shell, roughness: 0.58, metalness: 0.05 })
    const shellDark = new THREE.MeshStandardMaterial({ color: MASCOT.shellDark, roughness: 0.65, metalness: 0.05 })
    const belly = new THREE.MeshStandardMaterial({ color: MASCOT.belly, roughness: 0.78, metalness: 0.0 })
    const scarf = new THREE.MeshStandardMaterial({ color: MASCOT.scarf, roughness: 0.76, metalness: 0.02 })
    const ink = new THREE.MeshStandardMaterial({ color: MASCOT.ink, roughness: 0.35, metalness: 0.08 })
    const glass = new THREE.MeshStandardMaterial({ color: MASCOT.shellDark, roughness: 0.32, metalness: 0.25 })
    const lens = new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.16, depthWrite: false })
    const cheek = new THREE.MeshStandardMaterial({ color: MASCOT.cheek, roughness: 0.85, metalness: 0.0 })
    const white = new THREE.MeshBasicMaterial({ color: '#ffffff' })
    const shadow = new THREE.MeshBasicMaterial({ color: MASCOT.ink, transparent: true, opacity: 0.14, depthWrite: false })
    return { skin, shell, shellDark, belly, scarf, ink, glass, lens, cheek, white, shadow }
  }, [])

  // Dọn dẹp triệt để WebGL khi unmount hoặc rời trang đăng nhập.
  useEffect(() => {
    const dom = gl.domElement
    const onLost = (e: Event) => {
      e.preventDefault()
      onFallback2d()
    }
    dom.addEventListener('webglcontextlost', onLost)
    return () => {
      dom.removeEventListener('webglcontextlost', onLost)
      disposeSceneResources(scene, gl)
    }
  }, [gl, scene, onFallback2d])

  // Trạng thái nội bộ cho hoạt ảnh mượt (không trigger re-render React).
  const pointerTarget = useRef({ yaw: 0, pitch: 0 })
  const currentGaze = useRef({ yaw: 0, pitch: 0 })
  const blinkScaleRef = useRef(1)
  const coverBlendRef = useRef(0)
  const poseStartRef = useRef(performance.now())
  const lastActivityRef = useRef(performance.now())
  const lastFrameRef = useRef(performance.now())
  const fpsWindowRef = useRef({ frames: 0, start: performance.now() })

  // Đánh thức vòng vẽ mỗi khi tư thế thay đổi.
  useEffect(() => {
    poseStartRef.current = performance.now()
    lastActivityRef.current = performance.now()
    invalidate()
  }, [pose, poseKey, invalidate])

  // Theo dõi con trỏ chuột (tắt trên cảm ứng và khi bộ điều tiết tắt gaze).
  useEffect(() => {
    if (!gazeEnabled) {
      pointerTarget.current = { yaw: 0, pitch: 0 }
      invalidate()
      return
    }
    const onMove = (e: PointerEvent) => {
      if (e.pointerType === 'touch') return
      const nx = (e.clientX / Math.max(1, window.innerWidth)) * 2 - 1
      const ny = -((e.clientY / Math.max(1, window.innerHeight)) * 2 - 1)
      pointerTarget.current = clampGaze(nx, ny)
      lastActivityRef.current = performance.now()
      invalidate()
    }
    window.addEventListener('pointermove', onMove, { passive: true })
    return () => window.removeEventListener('pointermove', onMove)
  }, [gazeEnabled, invalidate])

  // Chớp mắt tất định 3–6 s theo hạt giống (setTimeout, không rAF).
  useEffect(() => {
    if (!visible || pose === 'sleepy' || pose === 'cover_eyes') {
      blinkScaleRef.current = 1
      return
    }
    const nextDelay = blinkScheduler(seed)
    let waitTimer: ReturnType<typeof setTimeout>
    let closeTimer: ReturnType<typeof setTimeout>
    const schedule = () => {
      waitTimer = setTimeout(() => {
        blinkScaleRef.current = 0.1
        lastActivityRef.current = performance.now()
        invalidate()
        closeTimer = setTimeout(() => {
          blinkScaleRef.current = 1
          lastActivityRef.current = performance.now()
          invalidate()
          schedule()
        }, 180)
      }, nextDelay())
    }
    schedule()
    return () => {
      clearTimeout(waitTimer)
      clearTimeout(closeTimer)
      blinkScaleRef.current = 1
    }
  }, [visible, pose, seed, invalidate])

  // Bộ đếm thời gian điều tiết ~30 FPS (hoặc 15 FPS) cho frameloop="demand"; tự nghỉ sau 3 s không tương tác.
  useEffect(() => {
    if (!visible || targetFps <= 0) return
    const intervalMs = Math.max(33, Math.round(1000 / targetFps))
    const timer = setInterval(() => {
      if (document.hidden) return
      const now = performance.now()
      const elapsedPose = now - poseStartRef.current
      const activeOneShot =
        (pose === 'wave' && elapsedPose <= WAVE_MS) ||
        (pose === 'bounce' && elapsedPose <= BOUNCE_MS) ||
        (pose === 'shake' && elapsedPose <= SHAKE_MS) ||
        (pose === 'cheer' && elapsedPose <= CHEER_MS) ||
        (pose === 'cover_eyes' && elapsedPose <= COVER_TRANSITION_MS + 100) ||
        (pose === 'idle' && coverBlendRef.current > 0.01)

      // Khi đang gõ form liên tục và không có chuyển tư thế cần thiết → dừng vẽ để tiết kiệm CPU.
      if (isTyping && !activeOneShot) return
      // Tạm dừng khi không có tương tác/chuyển động cần vẽ quá 3 giây.
      if (!activeOneShot && now - lastActivityRef.current > IDLE_DRAW_PAUSE_MS) return
      invalidate()
    }, intervalMs)
    return () => clearInterval(timer)
  }, [visible, targetFps, pose, isTyping, invalidate])

  useFrame(() => {
    const now = performance.now()
    const dt = Math.min(0.1, (now - lastFrameRef.current) / 1000)
    lastFrameRef.current = now

    // Đo FPS thực tế trong cửa sổ 1 giây để bộ điều tiết hạ bậc nếu máy yếu.
    fpsWindowRef.current.frames += 1
    const winMs = now - fpsWindowRef.current.start
    if (winMs >= 1000) {
      const fps = (fpsWindowRef.current.frames * 1000) / winMs
      fpsWindowRef.current = { frames: 0, start: now }
      onSampleFps(fps)
    }

    const t = now / 1000
    const elapsedPose = now - poseStartRef.current

    // 1) Thở nhẹ theo sin (2,5%, chu kỳ 4 s)
    if (bodyRef.current) {
      const s = 1 + Math.sin((t * Math.PI * 2) / BREATHE_PERIOD_S) * BREATHE_AMPLITUDE
      bodyRef.current.scale.set(s, s, s)
    }

    // 2) Nhún / nhảy mừng trên root
    if (rootRef.current) {
      let y = 0
      if (pose === 'bounce' && elapsedPose <= BOUNCE_MS) {
        y = Math.sin((elapsedPose / BOUNCE_MS) * Math.PI) * 0.16
      } else if (pose === 'cheer' && elapsedPose <= CHEER_MS) {
        y = Math.sin((elapsedPose / CHEER_MS) * Math.PI) * 0.28
      }
      rootRef.current.position.y = lerp(rootRef.current.position.y, y, 0.35)
    }

    // 3) Đầu: nhìn theo con trỏ (mượt, kẹp góc) + lắc lỗi / ngủ gật
    const targetYaw = pose === 'cover_eyes' || pose === 'sleepy' ? 0 : pointerTarget.current.yaw
    const targetPitch = pose === 'sleepy' ? 0.22 : pose === 'cover_eyes' ? 0.04 : pointerTarget.current.pitch
    currentGaze.current.yaw = lerp(currentGaze.current.yaw, targetYaw, 0.18)
    currentGaze.current.pitch = lerp(currentGaze.current.pitch, targetPitch, 0.18)

    if (headRef.current) {
      let extraYaw = 0
      let extraRoll = 0
      if (pose === 'shake' && elapsedPose <= SHAKE_MS) {
        extraYaw = Math.sin((elapsedPose / SHAKE_MS) * Math.PI * 3) * 0.22
      } else if (pose === 'sleepy') {
        extraRoll = Math.sin(t * 0.9) * 0.06 + 0.12
      }
      headRef.current.rotation.y = currentGaze.current.yaw + extraYaw
      headRef.current.rotation.x = currentGaze.current.pitch
      headRef.current.rotation.z = lerp(headRef.current.rotation.z, extraRoll, 0.14)
    }

    // 4) Mắt: chớp mắt hoặc nhắm nhẹ khi ngủ
    if (eyesRef.current) {
      const targetEyeY = pose === 'sleepy' ? 0.15 : blinkScaleRef.current
      eyesRef.current.scale.y = lerp(eyesRef.current.scale.y, targetEyeY, 0.45)
    }

    // 5) Tay: che mắt mượt (≤ 300 ms), vẫy chào 1 lần (≤ 1,2 s), giơ tay mừng
    const coverTarget = pose === 'cover_eyes' ? 1 : 0
    const coverStep = dt / (COVER_TRANSITION_MS / 1000)
    coverBlendRef.current = lerp(coverBlendRef.current, coverTarget, Math.min(1, coverStep * 1.6))
    const c = coverBlendRef.current

    if (leftArmRef.current && rightArmRef.current) {
      let leftPos: [number, number, number] = [-0.66, -0.02, 0.24]
      let rightPos: [number, number, number] = [0.66, -0.02, 0.24]
      let leftRotZ = 0.35
      let rightRotZ = -0.35

      if (c > 0.01) {
        // Đưa hai tay lên che mắt mượt mà, không lặp
        leftPos = [lerp(-0.66, -0.22, c), lerp(-0.02, 0.72, c), lerp(0.24, 0.62, c)]
        rightPos = [lerp(0.66, 0.22, c), lerp(-0.02, 0.72, c), lerp(0.24, 0.62, c)]
        leftRotZ = lerp(0.35, -0.75, c)
        rightRotZ = lerp(-0.35, 0.75, c)
      } else if (pose === 'wave' && elapsedPose <= WAVE_MS) {
        const w = Math.sin((elapsedPose / WAVE_MS) * Math.PI * 4) * 0.35
        rightPos = [0.74, 0.56, 0.26]
        rightRotZ = -2.2 + w
      } else if (pose === 'cheer' && elapsedPose <= CHEER_MS) {
        leftPos = [-0.74, 0.58, 0.24]
        rightPos = [0.74, 0.58, 0.24]
        leftRotZ = 2.3
        rightRotZ = -2.3
      }

      leftArmRef.current.position.set(leftPos[0], leftPos[1], leftPos[2])
      rightArmRef.current.position.set(rightPos[0], rightPos[1], rightPos[2])
      leftArmRef.current.rotation.z = leftRotZ
      rightArmRef.current.rotation.z = rightRotZ
    }
  })

  return (
    <group ref={rootRef} position={[0, -0.14, 0]}>
      {/* Bóng giả: đĩa mờ dưới chân (không shadow map) */}
      <mesh geometry={geo.shadow} material={mats.shadow} rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.82, 0]} />

      <group ref={bodyRef}>
        {/* Mai rùa vòm + viền mai nổi + mảng họa tiết mai phía sau lưng */}
        <mesh geometry={geo.shell} material={mats.shell} />
        <mesh geometry={geo.shellAccent} material={mats.shellDark} />
        {/* Bụng kem ấm phía trước */}
        <mesh geometry={geo.belly} material={mats.belly} />
        {/* Hai bàn chân + đuôi nhỏ */}
        <mesh geometry={geo.feet} material={mats.skin} />
        {/* Tay trái & phải */}
        <mesh ref={leftArmRef} geometry={geo.arm} material={mats.skin} position={[-0.66, -0.02, 0.24]} rotation={[0, 0, 0.35]} />
        <mesh ref={rightArmRef} geometry={geo.arm} material={mats.skin} position={[0.66, -0.02, 0.24]} rotation={[0, 0, -0.35]} />
      </group>

      {/* Khăn quàng xanh lam có nút thắt và 2 vạt khăn rủ */}
      <mesh geometry={geo.scarf} material={mats.scarf} />

      {/* Đầu chibi + mắt 4 chấm sáng + kính tròn có tròng + lông mày + má hồng + nụ cười */}
      <group ref={headRef} position={[0, 0.72, 0.08]}>
        <mesh geometry={geo.head} material={mats.skin} />
        <group ref={eyesRef}>
          <mesh geometry={geo.eyes} material={mats.ink} />
          <mesh geometry={geo.eyeGlints} material={mats.white} />
        </group>
        <mesh geometry={geo.faceInk} material={mats.ink} />
        <mesh geometry={geo.cheeks} material={mats.cheek} />
        <mesh geometry={geo.glasses} material={mats.glass} />
        <mesh geometry={geo.glassesLenses} material={mats.lens} />
      </group>
    </group>
  )
}

export function LoginScene({ pose, poseKey, isTyping, coarsePointer, seed = 20261201, onTap, onFallback2d }: LoginSceneProps) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const [inView, setInView] = useState(true)
  const [tabVisible, setTabVisible] = useState(() => (typeof document === 'undefined' ? true : !document.hidden))
  const [gov, setGov] = useState<GovernorState>(() => initialGovernorState(performance.now()))

  const quality = QUALITY_TIERS[gov.tier]

  useEffect(() => {
    if (quality.fallback2d) onFallback2d()
  }, [quality.fallback2d, onFallback2d])

  useEffect(() => {
    const onVis = () => setTabVisible(!document.hidden)
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [])

  useEffect(() => {
    const el = wrapRef.current
    if (!el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver((entries) => {
      if (entries[0]) setInView(entries[0].isIntersecting)
    })
    io.observe(el)
    return () => io.disconnect()
  }, [])

  function handleSampleFps(fps: number) {
    setGov((prev) => stepGovernor(prev, fps, performance.now()))
  }

  return (
    <div
      ref={wrapRef}
      aria-hidden="true"
      data-testid="mascot-3d"
      data-pose={pose}
      onClick={onTap}
      className="h-[240px] w-[240px] cursor-pointer select-none sm:h-[270px] sm:w-[270px]"
    >
      <Canvas
        frameloop="demand"
        dpr={quality.dpr}
        shadows={false}
        camera={{ position: [0, 0.2, 4.45], fov: 34 }}
        gl={{ alpha: true, antialias: quality.antialias, powerPreference: 'low-power' }}
        style={{ background: 'transparent', width: '100%', height: '100%', pointerEvents: 'none' }}
      >
        <hemisphereLight args={['#fffaf0', '#b8dcc7', 1.25]} />
        <directionalLight position={[2.4, 4.2, 4.5]} intensity={1.15} />
        <TurtleRig
          pose={pose}
          poseKey={poseKey}
          isTyping={isTyping}
          gazeEnabled={quality.gazeEnabled && !coarsePointer}
          targetFps={quality.targetFps}
          visible={inView && tabVisible}
          seed={seed}
          onSampleFps={handleSampleFps}
          onFallback2d={onFallback2d}
        />
      </Canvas>
    </div>
  )
}
