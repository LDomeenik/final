/*
 * 표준 재료 API입니다.
 * 재료 넣기 창의 그룹 검색(INV-03)과 캡처 확인 화면의 재료 매핑(INV-02)에서 사용합니다.
 */

import client from './client'

// GET /ingredients/?q= -> [{ ingredient_id, ingredient_name, group, default_storage, available_storages, quantity_mode, default_unit }]
// q: 재료명 검색어 (이름에 포함되거나 비슷한 재료를 유사도 높은 순으로)
export async function searchIngredients(q) {
  const { data } = await client.get('/ingredients/', { params: { q } })
  return data.results // 목록만 사용하므로 results만 돌려줌
}

// GET /ingredient-groups/?q= -> [{ group_id, group_name, category, icon }]
// q: 그룹명 검색어 (이름에 포함되거나 비슷한 그룹을 유사도 높은 순으로)
// 재료 넣기 창(INV-03 v2)은 재료 그룹 단위로 넣음 (서버가 그룹의 대표 재료로 저장)
export async function searchIngredientGroups(q) {
  const { data } = await client.get('/ingredient-groups/', { params: { q } })
  return data.results
}