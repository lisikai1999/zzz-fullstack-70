export const CELL_SIZE = 50
export const CELL_PAD = 2

export function gridToCanvas(x, y, offsetX = 0, offsetY = 0, scale = 1) {
  return {
    cx: (x * CELL_SIZE + CELL_SIZE / 2) * scale + offsetX,
    cy: (y * CELL_SIZE + CELL_SIZE / 2) * scale + offsetY
  }
}

export function canvasToGrid(cx, cy, offsetX = 0, offsetY = 0, scale = 1) {
  const x = Math.floor((cx - offsetX) / (CELL_SIZE * scale))
  const y = Math.floor((cy - offsetY) / (CELL_SIZE * scale))
  return { x, y }
}
