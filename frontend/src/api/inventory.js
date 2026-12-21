/*
 * 재고(내 재료) API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /inventory-items/ -> { summary: { total_count }, results }
export async function fetchInventory() {
  // client.get으로 요청하고, 응답에서 data만 돌려줌
  const { data } = await client.get('/inventory-items/')
  return data
}

// POST /inventory-items/ -> { created_items: [...내 재료 목록의 재고 형식...] }
// items: [{ ingredient_id, purchase_date }] (1~20건, 한 건이라도 오류면 전체 저장 안 함, 그 밖의 필드는 서버가 무시)
export async function createInventoryItems(items) {
  const { data } = await client.post('/inventory-items/', { items })
  return data
}