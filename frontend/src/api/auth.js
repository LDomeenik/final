/*
 * 로그인·로그아웃 API입니다.
 * 받은 토큰은 여기서 저장하고 지우므로, 화면에서는 함수만 부르면 됩니다.
 */

import client from './client'
import { clearTokens, getRefresh, setTokens } from './token'

// POST /auth/login/ -> { access, refresh, user }
export async function login(email, password) {
  const { data } = await client.post('/auth/login/', { email, password })
  setTokens(data.access, data.refresh)
  return data.user
}

// POST /auth/logout/ -> 204 (서버에서 refresh를 폐기)
export async function logout() {
  try {
    await client.post('/auth/logout/', { refresh: getRefresh() })
  } finally {
    // 서버 요청이 실패해도 이 브라우저에서는 반드시 로그아웃
    clearTokens()
  }
}
