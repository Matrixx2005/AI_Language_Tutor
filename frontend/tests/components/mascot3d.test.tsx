// Tuần 8 UI — Cảnh 3D Rùa Bảo: ngân sách tam giác/draw call thực tế từ Three.js + test dọn dẹp dispose/forceContextLoss khi unmount.
import { describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createTurtleGeometries, measureTurtleSceneBudget } from '../../src/components/mascot3d/turtleGeometry'
import { disposeSceneResources, SCENE_BUDGET } from '../../src/lib/mascot3d'

describe('Cảnh 3D Rùa Bảo — ngân sách & dọn dẹp WebGL', () => {
  it('số tam giác ≤ 6000 và số draw call ≤ 15 (đếm trực tiếp từ BufferGeometry)', () => {
    const budget = measureTurtleSceneBudget()
    expect(budget.withinBudget).toBe(true)
    expect(budget.triangles).toBeGreaterThan(500)
    expect(budget.triangles).toBeLessThanOrEqual(SCENE_BUDGET.maxTriangles)
    expect(budget.drawCalls).toBeGreaterThan(5)
    expect(budget.drawCalls).toBeLessThanOrEqual(SCENE_BUDGET.maxDrawCalls)
  })

  it('disposeSceneResources giải phóng toàn bộ THREE.Scene và gọi renderer.dispose + forceContextLoss', () => {
    const g = createTurtleGeometries()
    const mat = new THREE.MeshToonMaterial({ color: '#8fcf9f' })
    const scene = new THREE.Scene()
    scene.add(new THREE.Mesh(g.head, mat))
    scene.add(new THREE.Mesh(g.shell, mat))
    const geoSpy = vi.spyOn(g.head, 'dispose')
    const matSpy = vi.spyOn(mat, 'dispose')
    const renderer = { dispose: vi.fn(), forceContextLoss: vi.fn() }

    const res = disposeSceneResources(scene, renderer)
    expect(geoSpy).toHaveBeenCalledTimes(1)
    expect(matSpy).toHaveBeenCalledTimes(1)
    expect(renderer.dispose).toHaveBeenCalledTimes(1)
    expect(renderer.forceContextLoss).toHaveBeenCalledTimes(1)
    expect(res.contextLost).toBe(true)
    g.dispose()
  })
})
