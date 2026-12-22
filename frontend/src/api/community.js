/*
 * 커뮤니티 API입니다. (API 명세 2.6)
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /posts/feed/ -> { results, next, has_next }
// params: { scope, type, cursor } (scope: all | following, 값이 없는 항목은 보내지 않음, cursor는 이전 응답의 next)
export async function fetchFeed(params) {
  const { data } = await client.get('/posts/feed/', { params })
  return data
}

// GET /posts/{id}/ -> 게시글 상세 (삭제된 글 404, 볼 권한이 없는 비공개 글 403)
export async function fetchPost(id) {
  const { data } = await client.get(`/posts/${id}/`)
  return data
}

// GET /posts/feed/completions/ -> 자랑 글에 연결할 수 있는 최근 7일의 내 요리 완료 기록 (최신순)
// [{ completion_id, recipe_id, recipe_name, use_first_used_cnt, created_at }]
export async function fetchLinkableCompletions() {
  const { data } = await client.get('/posts/feed/completions/')
  return data.results
}

// POST /posts/feed/brag/ -> 201 게시글 상세
// body: { content, image_paths, completion_id } (image_paths는 uploadImage가 준 경로 1~5개, completion_id는 선택)
export async function createBrag(body) {
  const { data } = await client.post('/posts/feed/brag/', body)
  return data
}

// POST /posts/feed/recipe/ -> 201 게시글 상세 (레시피 탭에도 추가됨)
// body: { recipe_name, servings, dish_type, image_path, image_paths, content, ingredients, steps }
// ingredients: [{ ingredient_name, amount_text, group_id }], steps: [{ text, image_path }]
export async function createRecipePost(body) {
  const { data } = await client.post('/posts/feed/recipe/', body)
  return data
}

// PATCH /posts/{id}/ -> 게시글 상세 (레시피 공유 글은 createRecipePost와 같은 양식 전체를 보냄)
// body: { content, image_paths } 중 바꿀 값 (image_paths는 남길 사진까지 포함한 전체 목록)
export async function updatePost(id, body) {
  const { data } = await client.patch(`/posts/${id}/`, body)
  return data
}

// DELETE /posts/{id}/ -> 204
export async function deletePost(id) {
  await client.delete(`/posts/${id}/`)
}

// 좋아요 누르기 / 취소 -> { is_reacted, reaction_cnt } (여러 번 보내도 결과가 같음)
// POST /posts/{id}/reaction/ · DELETE /posts/{id}/reaction/
export async function addReaction(id) {
  const { data } = await client.post(`/posts/${id}/reaction/`)
  return data
}
export async function removeReaction(id) {
  const { data } = await client.delete(`/posts/${id}/reaction/`)
  return data
}

// GET /posts/{id}/comments/ -> 댓글 전부 (오래된 순, 답글은 댓글의 replies 안에)
export async function fetchComments(postId) {
  const { data } = await client.get(`/posts/${postId}/comments/`)
  return data.results
}

// POST /posts/{id}/comments/ -> 201 댓글
// body: { content, parent_id } (parent_id는 답글일 때만, 최상위 댓글 번호)
export async function createComment(postId, body) {
  const { data } = await client.post(`/posts/${postId}/comments/`, body)
  return data
}

// PATCH /comments/{id}/ -> 댓글
export async function updateComment(id, content) {
  const { data } = await client.patch(`/comments/${id}/`, { content })
  return data
}

// DELETE /comments/{id}/ -> 204
export async function deleteComment(id) {
  await client.delete(`/comments/${id}/`)
}
