/*
 * 커뮤니티 API입니다. (API 명세 2.6)
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /posts/feed/ -> { results, next, has_next }
// params: { type, cursor } (값이 없는 항목은 보내지 않음, cursor는 이전 응답의 next)
export async function fetchFeed(params) {
  const { data } = await client.get('/posts/feed/', { params })
  return data
}

// GET /posts/{id}/ -> 게시글 상세 (삭제된 글 404, 볼 권한이 없는 비공개 글 403)
export async function fetchPost(id) {
  const { data } = await client.get(`/posts/${id}/`)
  return data
}

// POST /posts/feed/brag/ -> 201 게시글 상세
// body: { content, image_paths, completion_id } (image_paths는 uploadImage가 준 경로 1~5개, completion_id는 선택)
export async function createBrag(body) {
  const { data } = await client.post('/posts/feed/brag/', body)
  return data
}

// PATCH /posts/{id}/ -> 게시글 상세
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
