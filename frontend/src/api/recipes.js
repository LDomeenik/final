/*
 * 레시피 API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /recipes/ -> { results, count, page, next, has_next }
// params: { q, dish_type, source, sort, page } (값이 없는 항목은 보내지 않음)
// source: public | user | favorite(내가 좋아요를 누른 레시피, 로그인 필요), sort: owned_cnt(보유 재료가 많은 순)
// 비회원이면 results의 owned_cnt·total_cnt가 null, is_liked는 false
export async function fetchRecipes(params) {
  const { data } = await client.get('/recipes/', { params })
  return data
}

// 좋아요 누르기 / 취소 -> { is_liked, like_cnt } (여러 번 보내도 결과가 같음)
// POST /recipes/{id}/like/ · DELETE /recipes/{id}/like/
export async function likeRecipe(id) {
  const { data } = await client.post(`/recipes/${id}/like/`)
  return data
}
export async function unlikeRecipe(id) {
  const { data } = await client.delete(`/recipes/${id}/like/`)
  return data
}

// GET /recipes/{id}/ -> 레시피 상세
// 비회원이면 owned_cnt·total_cnt와 재료의 owned_status가 null, can_complete는 false
// impressionId: 추천 카드에서 들어온 경우만 (응답의 recommendation에 추천 이유, 아니면 null)
export async function fetchRecipe(id, impressionId) {
  const { data } = await client.get(`/recipes/${id}/`, { params: { impression_id: impressionId } })
  return data
}

// POST /recommendations/ -> { basis, use_first_groups, recipes: [{ impression_id, section, recipe, reason, ... }] }
// trigger: home(자동 추천) | refresh(새로 추천 받기, 오늘 보여 준 레시피는 뒤로) | query(한 문장 요청)
// query: 요청 문장 1~100자 (trigger가 query일 때만). 요리와 관계없으면 status가 off_topic, 하루 30회를 넘으면 429
export async function createRecommendation(trigger, query) {
  const { data } = await client.post('/recommendations/', { trigger, query })
  return data
}

// POST /recommendations/impressions/{id}/click/ -> 204 (추천에서 상세로 들어왔음을 기록)
export async function recordImpressionClick(impressionId) {
  await client.post(`/recommendations/impressions/${impressionId}/click/`)
}

// GET /recipes/{id}/completion-preview/ -> { recipe_id, recipe_name, impression_id, ingredients }
// ingredients: 레시피 재료 중 보관 중인 내 재료 그룹만 한 줄씩 (lot_cnt, is_seasoning 포함)
// impressionId: 추천에서 들어온 경우만 (서버가 확인한 번호를 impression_id로 돌려줌, 아니면 null)
export async function fetchCompletionPreview(id, impressionId) {
  const { data } = await client.get(`/recipes/${id}/completion-preview/`, {
    params: { impression_id: impressionId },
  })
  return data
}

// POST /recipe-completions/ -> 201 처음 완료 / 200 같은 request_key 재요청 (처음 결과)
// body: { request_key, recipe_id, impression_id, used_up_group_ids, confirm_without_inventory }
export async function completeRecipe(body) {
  const { data } = await client.post('/recipe-completions/', body)
  return data
}
