const AGV_COLORS = [
  '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4',
  '#FFEAA7', '#DDA0DD', '#98D8C8', '#F7DC6F',
  '#BB8FCE', '#85C1E9', '#F1948A', '#7DCEA0',
  '#F0B27A', '#AED6F1', '#D7BDE2', '#A3E4D7',
  '#FAD7A0', '#A9CCE3', '#D2B4DE', '#A9DFBF'
]

export function getAgvColor(agvId) {
  return AGV_COLORS[(agvId - 1) % AGV_COLORS.length]
}

export const STATUS_COLORS = {
  idle: '#4ECDC4',
  moving: '#45B7D1',
  charging: '#FFEAA7',
  deadlocked: '#FF6B6B',
  error: '#E74C3C'
}

export const NODE_COLORS = {
  floor: '#F8F9FA',
  shelf: '#8B6914',
  charger: '#27AE60',
  nogo: '#2C3E50',
  pickup: '#3498DB',
  dropoff: '#E67E22'
}
