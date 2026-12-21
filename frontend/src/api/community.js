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
