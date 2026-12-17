/*
 * 재고(냉장고) API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /inventory-items/ -> { summary, results }
// storage: 'fridge' | 'freezer' | 'room' (생략하면 전체)
export async function fetchInventory(storage) {
  // client.get으로 요청하고, 응답에서 data만 돌려줌
  const { data } = await client.get('/inventory-items/', { params: { storage } })
  return data
}

// GET /inventory-items/{item_id}/ -> 재고 상세 (목록의 재고 형식 + status, remaining_value, events 등)
export async function fetchInventoryItem(itemId) {
  const { data } = await client.get(`/inventory-items/${itemId}/`)
  return data
}

// POST /inventory-items/{item_id}/use-up/ -> { item_id, status, value_delta, message, score, ... }
export async function useUpItem(itemId) {
  const { data } = await client.post(`/inventory-items/${itemId}/use-up/`)
  return data
}

// POST /inventory-items/{item_id}/discard/ -> 응답 형식은 다 씀과 같음
export async function discardItem(itemId) {
  const { data } = await client.post(`/inventory-items/${itemId}/discard/`)
  return data
}

// POST /inventory-items/ -> { created_items: [...냉장고 목록의 재고 형식...] }
// items: [{ ingredient_id, quantity, unit, purchase_date, storage, price }] (1~20건, 한 건이라도 오류면 전체 저장 안 함)
export async function createInventoryItems(items) {
  const { data } = await client.post('/inventory-items/', { items })
  return data
}

// PATCH /inventory-items/{item_id}/ -> 재고 상세 형식 (score는 null)
// changes: 한 번에 한 종류만 { is_opened: true } | { remaining_quantity: 2 } | { remaining_level: 'half' } | { expected_expiry_date: '2026-12-20' }
export async function updateInventoryItem(itemId, changes) {
  const { data } = await client.patch(`/inventory-items/${itemId}/`, changes)
  return data
}

// POST /inventory-items/{item_id}/move/ -> { item, new_item, thawed }
// storage: 'fridge' | 'freezer' | 'room' (P0는 통째로만 옮기므로 quantity는 보내지 않음)
export async function moveInventoryItem(itemId, storage) {
  const { data } = await client.post(`/inventory-items/${itemId}/move/`, { storage })
  return data
}
