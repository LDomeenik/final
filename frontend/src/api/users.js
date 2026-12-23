/*
 * 사용자 프로필과 팔로우 API입니다. (AUTH-03·05, COM-09, API 명세 2.7)
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import { useAuthStore } from '@/stores/auth'

import client from './client'

// GET /users/{id}/ -> 프로필 (비공개 계정이고 승인된 팔로워가 아니면 can_view = false)
export async function fetchProfile(id) {
  const { data } = await client.get(`/users/${id}/`)
  return data
}

// GET /users/{id}/posts/ -> 그 사용자의 글 { results, next, has_next }
// board: 'feed'(볼 수 없는 비공개 계정이면 빈 목록) | 'share'(비공개 계정이어도 보임)
export async function fetchUserPosts(id, board, cursor) {
  const { data } = await client.get(`/users/${id}/posts/`, { params: { board, cursor } })
  return data
}

// 팔로우(비공개 계정이면 요청) / 언팔로우·요청 취소 -> { follow_status, follower_cnt }
// follow_status: none | requested | accepted
export async function followUser(id) {
  const { data } = await client.post(`/users/${id}/follow/`)
  return data
}
export async function unfollowUser(id) {
  const { data } = await client.delete(`/users/${id}/follow/`)
  return data
}

// GET /users/{id}/followers/ · /followings/ -> { results, next, has_next }
// kind: 'followers' | 'followings'
export async function fetchFollowList(id, kind, cursor) {
  const { data } = await client.get(`/users/${id}/${kind}/`, { params: { cursor } })
  return data
}

// DELETE /users/me/followers/{id}/ -> 204 (내 팔로워 삭제)
export async function removeFollower(id) {
  await client.delete(`/users/me/followers/${id}/`)
}

// GET /users/me/follow-requests/ -> 받은 요청 { results, next, has_next }
export async function fetchFollowRequests(cursor) {
  const { data } = await client.get('/users/me/follow-requests/', { params: { cursor } })
  return data
}

// 받은 요청 승인 / 거절
export async function acceptFollowRequest(id) {
  await client.post(`/users/me/follow-requests/${id}/accept/`)
}
export async function rejectFollowRequest(id) {
  await client.post(`/users/me/follow-requests/${id}/reject/`)
}

// PATCH /users/me/ -> 내 정보 + auto_accepted_cnt (보낸 값만 바뀜, 헤더의 사용자 정보도 바로 바꿈)
export async function updateProfile(body) {
  const { data } = await client.patch('/users/me/', body)
  useAuthStore().user = data
  return data
}

// 공개 여부 변경 (공개로 바꾸면 auto_accepted_cnt에 자동 승인된 요청 수)
export function updateVisibility(isPublic) {
  return updateProfile({ is_public: isPublic })
}
