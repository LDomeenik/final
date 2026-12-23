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

// POST /inventory-items/turn-off/ -> { group_id, turned_off: [{ item_id, event_id }], message, revertible_until }
// 칩 끄기: 그 그룹의 보관 중인 건 전부 없음 처리
export async function turnOffGroup(groupId) {
  const { data } = await client.post('/inventory-items/turn-off/', { group_id: groupId })
  return data
}

// POST /inventory-items/use-oldest/ -> { group_id, item_id, event_id, remaining_lot_cnt, message, revertible_until }
// 1건 다 씀: 그 그룹에서 얼리지 않은 것 중 가장 오래된 건 (모두 얼렸으면 얼린 건)
export async function useOldestItem(groupId) {
  const { data } = await client.post('/inventory-items/use-oldest/', { group_id: groupId })
  return data
}

// POST /inventory-items/set-frozen/ -> { group_id, is_frozen, lot_cnt }
// 얼림 표시·해제: 그 그룹의 보관 중인 건 전부 (이벤트가 없어 되돌리기 대신 반대로 다시 부름)
export async function setGroupFrozen(groupId, isFrozen) {
  const { data } = await client.post('/inventory-items/set-frozen/', {
    group_id: groupId,
    is_frozen: isFrozen,
  })
  return data
}

// POST /inventory-events/revert/ -> { reverted: [{ event_id, reverted_event_id, item_id, item_status }] }
// 칩 처리 되돌리기: 이벤트 여러 개를 한 번에 (하나라도 안 되면 전부 실패)
export async function revertEvents(eventIds) {
  const { data } = await client.post('/inventory-events/revert/', { event_ids: eventIds })
  return data
}