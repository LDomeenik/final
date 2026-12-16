/*
 * 냉장고 칸 정보입니다.
 * API의 zone 값을 화면 순서와 이름으로 바꿀 때 사용합니다. (칸 규칙은 API 명세 0.7 zone)
 */

// 냉장고 칸 (화면에 그리는 순서, API의 zone 값과 화면 이름)
export const ZONES = [
  { key: 'freezer', label: '냉동' },
  { key: 'fridge_shelf', label: '냉장 선반' },
  { key: 'vegetable', label: '채소칸' },
  { key: 'door', label: '도어' },
  { key: 'room_shelf', label: '실온 선반' },
]

// zone 값 -> 화면 이름 (예: 'vegetable' -> '채소칸')
export function getZoneLabel(zoneKey) {
  return ZONES.find((zone) => zone.key === zoneKey)?.label ?? zoneKey
}

// 보관 위치 (API의 storage 값과 화면 이름)
export const STORAGE_LABELS = {
  fridge: '냉장',
  freezer: '냉동',
  room: '실온',
}

// storage 값 -> 화면 이름 (예: 'fridge' -> '냉장')
export function getStorageLabel(storage) {
  return STORAGE_LABELS[storage] ?? storage
}
