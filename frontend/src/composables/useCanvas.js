import { ref, onMounted, onUnmounted, watch } from 'vue'
import { CELL_SIZE, gridToCanvas, canvasToGrid } from '../utils/grid'
import { getAgvColor, STATUS_COLORS, NODE_COLORS } from '../utils/colors'

export function useCanvas(canvasRef, warehouseStore, agvStore) {
  const offsetX = ref(20)
  const offsetY = ref(20)
  const scale = ref(1)
  const hoveredCell = ref(null)

  let ctx = null
  let animId = null
  let dirty = true
  let dragging = false
  let dragStart = { x: 0, y: 0 }

  function markDirty() { dirty = true }

  function render() {
    if (!ctx || !dirty) {
      animId = requestAnimationFrame(render)
      return
    }
    dirty = false

    const canvas = canvasRef.value
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    ctx.save()
    ctx.translate(offsetX.value, offsetY.value)
    ctx.scale(scale.value, scale.value)

    drawGrid()
    drawNodes()
    drawEdges()
    drawPaths()
    drawAgvs()
    drawHover()

    ctx.restore()
    animId = requestAnimationFrame(render)
  }

  function drawGrid() {
    const w = warehouseStore.gridWidth
    const h = warehouseStore.gridHeight
    ctx.strokeStyle = '#E0E0E0'
    ctx.lineWidth = 0.5
    for (let x = 0; x <= w; x++) {
      ctx.beginPath()
      ctx.moveTo(x * CELL_SIZE, 0)
      ctx.lineTo(x * CELL_SIZE, h * CELL_SIZE)
      ctx.stroke()
    }
    for (let y = 0; y <= h; y++) {
      ctx.beginPath()
      ctx.moveTo(0, y * CELL_SIZE)
      ctx.lineTo(w * CELL_SIZE, y * CELL_SIZE)
      ctx.stroke()
    }
  }

  function drawNodes() {
    for (const node of warehouseStore.nodes) {
      const x = node.x * CELL_SIZE
      const y = node.y * CELL_SIZE
      const color = NODE_COLORS[node.node_type] || NODE_COLORS.floor
      ctx.fillStyle = color
      ctx.fillRect(x + 1, y + 1, CELL_SIZE - 2, CELL_SIZE - 2)

      if (node.node_type === 'nogo') {
        ctx.strokeStyle = '#E74C3C'
        ctx.lineWidth = 2
        ctx.beginPath()
        ctx.moveTo(x + 5, y + 5)
        ctx.lineTo(x + CELL_SIZE - 5, y + CELL_SIZE - 5)
        ctx.moveTo(x + CELL_SIZE - 5, y + 5)
        ctx.lineTo(x + 5, y + CELL_SIZE - 5)
        ctx.stroke()
      }

      if (node.node_type === 'charger') {
        ctx.fillStyle = '#FFF'
        ctx.font = `${CELL_SIZE * 0.5}px sans-serif`
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.fillText('⚡', x + CELL_SIZE / 2, y + CELL_SIZE / 2)
      }
    }
  }

  function drawEdges() {
    ctx.strokeStyle = '#95A5A6'
    ctx.lineWidth = 1
    for (const edge of warehouseStore.edges) {
      if (edge.direction === 'oneway') {
        const from = gridToCanvas(edge.from_x, edge.from_y, 0, 0, 1)
        const to = gridToCanvas(edge.to_x, edge.to_y, 0, 0, 1)
        ctx.beginPath()
        ctx.setLineDash([4, 4])
        ctx.moveTo(from.cx, from.cy)
        ctx.lineTo(to.cx, to.cy)
        ctx.stroke()
        ctx.setLineDash([])

        // Arrow
        const angle = Math.atan2(to.cy - from.cy, to.cx - from.cx)
        const midX = (from.cx + to.cx) / 2
        const midY = (from.cy + to.cy) / 2
        ctx.beginPath()
        ctx.moveTo(midX + 8 * Math.cos(angle), midY + 8 * Math.sin(angle))
        ctx.lineTo(midX - 6 * Math.cos(angle - 0.5), midY - 6 * Math.sin(angle - 0.5))
        ctx.lineTo(midX - 6 * Math.cos(angle + 0.5), midY - 6 * Math.sin(angle + 0.5))
        ctx.closePath()
        ctx.fillStyle = '#95A5A6'
        ctx.fill()
      }
    }
  }

  function drawPaths() {
    const paths = agvStore.paths
    for (const [agvIdStr, path] of Object.entries(paths)) {
      if (!path || path.length < 2) continue
      const agvId = parseInt(agvIdStr)
      ctx.strokeStyle = getAgvColor(agvId)
      ctx.lineWidth = 2
      ctx.globalAlpha = 0.4
      ctx.setLineDash([6, 3])
      ctx.beginPath()
      for (let i = 0; i < path.length; i++) {
        const pos = gridToCanvas(path[i][0], path[i][1], 0, 0, 1)
        if (i === 0) ctx.moveTo(pos.cx, pos.cy)
        else ctx.lineTo(pos.cx, pos.cy)
      }
      ctx.stroke()
      ctx.setLineDash([])
      ctx.globalAlpha = 1
    }
  }

  function drawAgvs() {
    for (const agv of agvStore.agvs) {
      const pos = gridToCanvas(agv.x, agv.y, 0, 0, 1)
      const radius = CELL_SIZE * 0.35

      // Status ring
      ctx.beginPath()
      ctx.arc(pos.cx, pos.cy, radius + 3, 0, Math.PI * 2)
      ctx.strokeStyle = STATUS_COLORS[agv.status] || STATUS_COLORS.idle
      ctx.lineWidth = 3
      ctx.stroke()

      // AGV body
      ctx.beginPath()
      ctx.arc(pos.cx, pos.cy, radius, 0, Math.PI * 2)
      ctx.fillStyle = getAgvColor(agv.id)
      ctx.fill()

      // ID label
      ctx.fillStyle = '#FFF'
      ctx.font = `bold ${CELL_SIZE * 0.28}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(agv.id, pos.cx, pos.cy)

      // Deadlock pulse
      if (agv.status === 'deadlocked') {
        ctx.beginPath()
        ctx.arc(pos.cx, pos.cy, radius + 8, 0, Math.PI * 2)
        ctx.strokeStyle = 'rgba(231, 76, 60, 0.5)'
        ctx.lineWidth = 2
        ctx.stroke()
      }
    }
  }

  function drawHover() {
    if (!hoveredCell.value) return
    const { x, y } = hoveredCell.value
    ctx.strokeStyle = '#3498DB'
    ctx.lineWidth = 2
    ctx.strokeRect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
  }

  function setupEvents() {
    const canvas = canvasRef.value

    canvas.addEventListener('wheel', (e) => {
      e.preventDefault()
      const factor = e.deltaY > 0 ? 0.9 : 1.1
      scale.value = Math.max(0.3, Math.min(3, scale.value * factor))
      markDirty()
    })

    canvas.addEventListener('mousedown', (e) => {
      dragging = true
      dragStart = { x: e.clientX - offsetX.value, y: e.clientY - offsetY.value }
    })

    canvas.addEventListener('mousemove', (e) => {
      if (dragging) {
        offsetX.value = e.clientX - dragStart.x
        offsetY.value = e.clientY - dragStart.y
        markDirty()
      } else {
        const rect = canvas.getBoundingClientRect()
        const mx = e.clientX - rect.left
        const my = e.clientY - rect.top
        hoveredCell.value = canvasToGrid(mx, my, offsetX.value, offsetY.value, scale.value)
        markDirty()
      }
    })

    canvas.addEventListener('mouseup', () => { dragging = false })
    canvas.addEventListener('mouseleave', () => {
      dragging = false
      hoveredCell.value = null
      markDirty()
    })
  }

  onMounted(() => {
    const canvas = canvasRef.value
    canvas.width = canvas.parentElement.clientWidth
    canvas.height = canvas.parentElement.clientHeight
    ctx = canvas.getContext('2d')
    setupEvents()
    render()

    window.addEventListener('resize', () => {
      canvas.width = canvas.parentElement.clientWidth
      canvas.height = canvas.parentElement.clientHeight
      markDirty()
    })
  })

  onUnmounted(() => {
    if (animId) cancelAnimationFrame(animId)
  })

  watch(() => [agvStore.agvs, agvStore.paths, warehouseStore.nodes], markDirty, { deep: true })

  return { hoveredCell, scale, markDirty }
}
