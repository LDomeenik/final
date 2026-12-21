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
