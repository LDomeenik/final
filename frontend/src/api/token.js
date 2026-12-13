/*
 * 로그인 토큰을 저장·조회·삭제하는 파일입니다.
 * access는 메모리(Pinia), refresh는 localStorage에 둡니다. (API 명세 0.1)
 * 토큰 저장 위치는 이 파일에서만 정합니다.
 */

import { useAuthStore } from '@/stores/auth'

const REFRESH_KEY = 'refresh_token'

// API 요청에 붙일 access 꺼내기 (없으면 null)
export function getAccess() {
  return useAuthStore().access
}

// 재발급에 쓸 refresh 꺼내기 (없으면 null)
export function getRefresh() {
  return localStorage.getItem(REFRESH_KEY)
}

// 로그인·회원가입·재발급 성공 시 두 토큰 저장
export function setTokens(access, refresh) {
  useAuthStore().access = access
  localStorage.setItem(REFRESH_KEY, refresh)
}

// 로그아웃·재발급 실패 시 두 토큰과 사용자 정보 삭제
export function clearTokens() {
  useAuthStore().access = null
  useAuthStore().user = null
  localStorage.removeItem(REFRESH_KEY)
}
