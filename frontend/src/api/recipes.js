/*
 * 레시피 API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /recipes/ -> { results, count, page, next, has_next }
// params: { q, dish_type, page } (값이 없는 항목은 보내지 않음)
// 비회원이면 results의 owned_cnt·total_cnt가 null
export async function fetchRecipes(params) {
  const { data } = await client.get('/recipes/', { params })
  return data
}

// GET /recipes/{id}/ -> 레시피 상세
// 비회원이면 owned_cnt·total_cnt와 재료의 owned_status가 null, can_complete는 false
export async function fetchRecipe(id) {
  const { data } = await client.get(`/recipes/${id}/`)
  return data
}

// POST /recommendations/ -> { basis, use_first_groups, recipes: [{ impression_id, section, recipe, reason, ... }] }
// trigger: home(자동 추천) | refresh(새로 추천 받기, 오늘 보여 준 레시피는 뒤로)
export async function createRecommendation(trigger) {
  const { data } = await client.post('/recommendations/', { trigger })
  return data
}

// GET /recipes/{id}/completion-preview/ -> { recipe_id, recipe_name, impression_id, ingredients }
// ingredients: 레시피 재료 중 보관 중인 내 재료 그룹만 한 줄씩 (lot_cnt, is_seasoning 포함)
export async function fetchCompletionPreview(id) {
  const { data } = await client.get(`/recipes/${id}/completion-preview/`)
  return data
}

// POST /recipe-completions/ -> 201 처음 완료 / 200 같은 request_key 재요청 (처음 결과)
// body: { request_key, recipe_id, used_up_group_ids, confirm_without_inventory }
export async function completeRecipe(body) {
  const { data } = await client.post('/recipe-completions/', body)
  return data
}
