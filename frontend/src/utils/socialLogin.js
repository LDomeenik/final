/*
 * 소셜 로그인 화면으로 보내고, 돌아왔을 때 내가 보낸 요청이 맞는지 확인합니다. (AUTH-06)
 * state: 보낼 때 만든 무작위 글자. 돌아온 주소의 state와 같아야 진행합니다.
 * (다른 사람이 만든 로그인 주소를 눌러 그 사람 계정으로 로그인되는 것을 막음)
 */

const STORAGE_KEY = 'social-login'

export const PROVIDER_NAMES = { google: 'Google', kakao: '카카오', naver: '네이버' }

// 로그인 화면으로 이동 (redirect: 로그인한 뒤 갈 주소)
export function startSocialLogin({ provider, authorize_url: url }, redirect) {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  const state = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ provider, state, redirect }))
  window.location.assign(`${url}&state=${state}`)
}

// 돌아온 요청 확인 (한 번 쓰면 지움) -> 맞으면 { redirect }, 아니면 null
export function finishSocialLogin(provider, state) {
  const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? 'null')
  sessionStorage.removeItem(STORAGE_KEY)
  if (!saved || saved.provider !== provider || saved.state !== state) return null
  return { redirect: saved.redirect }
}
