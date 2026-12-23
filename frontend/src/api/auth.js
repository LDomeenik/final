/*
 * 회원가입·로그인·로그아웃·비밀번호 변경·탈퇴 API입니다.
 * 받은 토큰은 여기서 저장하고 지우므로, 화면에서는 함수만 부르면 됩니다.
 */

import { useAuthStore } from '@/stores/auth'

import client from './client'
import { clearTokens, getRefresh, setTokens } from './token'

// POST /auth/login/ -> { access, refresh, user }
export async function login(email, password) {
  const { data } = await client.post('/auth/login/', { email, password })
  setTokens(data.access, data.refresh)
  useAuthStore().user = data.user
}

// POST /auth/email/send-code/ -> { expires_in, resend_after, is_console }
export async function sendEmailCode(email) {
  const { data } = await client.post('/auth/email/send-code/', { email })
  return data
}

// POST /auth/password-reset/send-code/ -> { expires_in, resend_after, is_console } (비밀번호 찾기)
export async function sendResetCode(email) {
  const { data } = await client.post('/auth/password-reset/send-code/', { email })
  return data
}

// POST /auth/password-reset/ -> 204 (새 비밀번호 저장, 로그인해 둔 기기는 모두 로그아웃)
// form: { email, email_token, new_password, new_password_confirm }
export async function resetPassword(form) {
  await client.post('/auth/password-reset/', form)
}

// POST /auth/email/verify-code/ -> 가입하거나 비밀번호를 바꿀 때 보낼 인증 토큰
export async function verifyEmailCode(email, code) {
  const { data } = await client.post('/auth/email/verify-code/', { email, code })
  return data.email_token
}

// POST /auth/signup/ -> { access, refresh, user } (가입 즉시 로그인 상태)
export async function signup(form) {
  const { data } = await client.post('/auth/signup/', form)
  setTokens(data.access, data.refresh)
  useAuthStore().user = data.user
}

// GET /auth/social/ -> 쓸 수 있는 소셜 로그인 [{ provider, authorize_url }]
export async function fetchSocialProviders() {
  const { data } = await client.get('/auth/social/')
  return data.results
}

// POST /auth/social/{provider}/ -> 가입한 사람이면 로그인하고 null, 처음이면 가입 토큰
export async function socialLogin(provider, code, state) {
  const { data } = await client.post(`/auth/social/${provider}/`, { code, state })
  if (data.is_new) return data.signup_token
  setTokens(data.access, data.refresh)
  useAuthStore().user = data.user
  return null
}

// POST /auth/social/signup/ -> { access, refresh, user } (가입 즉시 로그인 상태)
// form: { signup_token, nickname, region_code, household_size, preferred_cuisines }
export async function socialSignup(form) {
  const { data } = await client.post('/auth/social/signup/', form)
  setTokens(data.access, data.refresh)
  useAuthStore().user = data.user
}

// GET /users/me/ -> 새로고침으로 사라진 사용자 정보를 다시 채움
export async function loadMe() {
  const { data } = await client.get('/users/me/')
  useAuthStore().user = data
}

// GET /auth/check-email/ -> { available, message }
export async function checkEmail(email) {
  const { data } = await client.get('/auth/check-email/', { params: { email } })
  return data
}

// GET /auth/check-nickname/ -> { available, message }
export async function checkNickname(nickname) {
  const { data } = await client.get('/auth/check-nickname/', { params: { nickname } })
  return data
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

// POST /users/me/password/ -> 204 (서버가 모든 refresh를 폐기하므로 이 브라우저의 토큰도 지움)
export async function changePassword(form) {
  await client.post('/users/me/password/', form)
  clearTokens()
}

// POST /users/me/withdraw/ -> 204 (소셜로 가입한 계정은 비밀번호 없이, 되돌릴 수 없음, 성공하면 이 브라우저의 토큰도 지움)
export async function withdraw(password) {
  await client.post('/users/me/withdraw/', { password })
  clearTokens()
}
