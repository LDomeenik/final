/*
 * 모든 API 요청이 거치는 공통 설정 파일입니다.
 * 토큰 자동 첨부, 에러 형식 통일, 401일 때 토큰 재발급·로그인 화면 이동을 처리합니다.
 * 기능별 API 함수(api/inventory.js 등)는 axios 대신 이 client를 불러서 씁니다.
 */

import axios from 'axios'

import router from '@/router'

import { clearTokens, getAccess, getRefresh, setTokens } from './token'

// 백엔드 주소 (.env의 VITE_API_BASE_URL)
const BASE_URL = import.meta.env.VITE_API_BASE_URL

// 백엔드 주소와 기본 설정
const client = axios.create({
  baseURL: BASE_URL,
  timeout: 30000, // 응답 대기 시간: 캡처 인식(최대 20초)을 고려해 30초
})

// 요청을 보내기 전: access가 있으면 헤더에 붙임
client.interceptors.request.use(async (config) => {
  // 새로고침하면 access가 사라짐. 비회원도 되는 API는 401이 안 와서 비회원 응답을 받게 되므로 먼저 재발급
  // /auth/ 주소는 access가 필요 없어 제외 (로그아웃은 요청에 담은 refresh가 그대로 폐기돼야 함)
  if (!getAccess() && getRefresh() && !config.url.startsWith('/auth/')) {
    try {
      await refreshTokens()
    } catch (error) {
      // refresh가 만료됐으면 지우고 비회원으로 보냄 (연결 오류면 로그인 상태는 그대로 둠)
      if (error.response?.status === 401) clearTokens()
    }
  }

  const access = getAccess()
  if (access) {
    config.headers.Authorization = `Bearer ${access}` // JWT 인증 형식
  }
  return config
})

// 진행 중인 재발급 요청 (여러 요청이 동시에 401을 받아도 재발급은 한 번만 보내고 결과를 함께 기다림)
let refreshing = null

// refresh로 새 access·refresh 받기
function refreshTokens() {
  if (!refreshing) {
    refreshing = withTabLock(requestTokens).finally(() => {
      refreshing = null
    })
  }
  return refreshing
}

// refresh는 한 번 쓰면 폐기되므로, 차례가 온 뒤에 저장된 값을 읽음 (앞 탭이 새 값으로 바꿨을 수 있음)
async function requestTokens() {
  // client가 아닌 axios로 보냄: 재발급 요청의 401이 다시 이 인터셉터로 들어와 반복되지 않게
  const response = await axios.post(`${BASE_URL}/auth/token/refresh/`, { refresh: getRefresh() })
  setTokens(response.data.access, response.data.refresh)
}

// 여러 탭이 동시에 재발급하지 않게 한 탭씩 차례로 실행 (이 기능이 없는 환경이면 바로 실행)
function withTabLock(run) {
  return navigator.locks ? navigator.locks.request('refresh-token', run) : run()
}

// 로그인 화면으로 이동 (가려던 주소는 redirect에 저장)
function goToLogin() {
  const current = router.currentRoute.value
  if (current.name !== 'login') {
    router.push({ name: 'login', query: { redirect: current.fullPath } })
  }
}

// 응답을 받은 뒤: 401이면 재발급 후 다시 보내고, 에러는 API 명세의 공통 형식으로 정리
client.interceptors.response.use(
  // 성공: 그대로 돌려줌
  (response) => response,

  // 실패
  async (error) => {
    // 서버가 보낸 {"error": {code, message, fields}}를 꺼냄 (서버 응답이 없으면 연결 오류)
    const apiError = error.response?.data?.error ?? {
      code: 'network_error',
      message: '서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.',
    }
    const original = error.config

    // 401 처리 규칙 (API 명세 0.1). 로그인 실패(invalid_credentials)는 메시지만 보여주므로 제외
    if (error.response?.status === 401 && apiError.code !== 'invalid_credentials') {
      // 1. 재발급은 요청 하나당 한 번만 시도 -> 성공하면 원래 요청을 새 access로 다시 보냄
      if (getRefresh() && !original.retried) {
        original.retried = true
        try {
          await refreshTokens()
          return client(original)
        } catch {
          // 재발급도 실패 -> 아래 2번으로
        }
      }

      // 2. refresh가 없거나 재발급 실패 -> 토큰 삭제 후 로그인 화면으로
      clearTokens()
      goToLogin()
    }

    // 화면에서는 catch로 { status, code, message, fields }를 받음
    return Promise.reject({ status: error.response?.status ?? 0, ...apiError })
  },
)

export default client
