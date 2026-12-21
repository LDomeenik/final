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
