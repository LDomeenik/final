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
// trigger: home(자동 추천) | refresh(새로 추천 받기, 오늘 보여 준 레시피는 뒤로) | query(한 문장 요청) | ingredient(고른 재료로 추천)
// params.group_ids: 고른 재료 그룹 1~10개 (trigger가 ingredient일 때만)
// params.query: 요청 문장 1~100자 (trigger가 query일 때만). 요리와 관계없으면 status가 off_topic, 하루 30회를 넘으면 429
export async function createRecommendation(trigger, params) {
  const { data } = await client.post('/recommendations/', { trigger, ...params })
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

// GET /recipe-completions/recent/ -> 지금 취소할 수 있는 내 요리 완료 (최신순)
// [{ completion_id, recipe_id, recipe_name, created_at, revertible_until }]
export async function fetchCancellableCompletions() {
  const { data } = await client.get('/recipe-completions/recent/')
  return data.results
}

// GET /recipe-completions/{id}/revert/ -> 취소하면 바뀌는 것 미리 보기 (저장하지 않음)
// { recipe_name, restored_items, score: { delta, cook_delta }, badges_revoked, deleted_posts, revertible_until }
export async function previewCompletionCancel(id) {
  const { data } = await client.get(`/recipe-completions/${id}/revert/`)
  return data
}

// POST /recipe-completions/{id}/revert/ -> 요리 완료 취소 (응답은 미리 보기와 같은 형식)
// deletePosts: 자랑 글이 함께 삭제되는 것을 확인했는지 (글이 있는데 false면 409)
export async function cancelCompletion(id, deletePosts) {
  const { data } = await client.post(`/recipe-completions/${id}/revert/`, {
    delete_posts: deletePosts,
  })
  return data
}

// GET /recipes/{id}/share/ -> 이 레시피를 받을 수 있는 사람 (나를 팔로우하는 사람)
// [{ id, nickname, profile_image_url, is_sent }]
export async function fetchShareTargets(id) {
  const { data } = await client.get(`/recipes/${id}/share/`)
  return data.results
}

// POST /recipes/{id}/share/ -> 고른 사람에게 알림으로 보내기, 새로 보낸 사람 수
export async function shareRecipe(id, userIds) {
  const { data } = await client.post(`/recipes/${id}/share/`, { user_ids: userIds })
  return data.sent_cnt
}
