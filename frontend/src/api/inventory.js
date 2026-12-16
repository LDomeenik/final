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
