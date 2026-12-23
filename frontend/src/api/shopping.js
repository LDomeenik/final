/*
 * 장보기 메모 API입니다. (REC-08, API 명세 3.8)
 * 화면에서는 axios 대신 stores/shopping.js를 통해 사용합니다.
 */

import client from './client'

// GET /shopping-memos/ -> { todo, done, rebuy_groups }
// todo(살 것)·done(최근에 산 것 20개): [{ memo_id, group_id, name, is_done, done_at, created_at }]
// rebuy_groups(최근 14일 안에 다 쓴 재료): [{ group_id, group_name, last_used_at }]
export async function fetchShoppingMemos() {
  const { data } = await client.get('/shopping-memos/')
  return data
}

// POST /shopping-memos/ -> 메모 (이미 살 것에 있으면 그 메모)
// body: { group_id } 또는 { name }
export async function createShoppingMemo(body) {
  const { data } = await client.post('/shopping-memos/', body)
  return data
}

// PATCH /shopping-memos/{id}/ -> 메모와 badges_earned (샀음 표시·해제)
export async function updateShoppingMemo(memoId, isDone) {
  const { data } = await client.patch(`/shopping-memos/${memoId}/`, { is_done: isDone })
  return data
}

// DELETE /shopping-memos/{id}/ -> 204
export async function deleteShoppingMemo(memoId) {
  await client.delete(`/shopping-memos/${memoId}/`)
}
