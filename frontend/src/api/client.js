/*
 * 모든 API 요청이 거치는 공통 설정 파일입니다.
 * 토큰 자동 첨부, 에러 형식 통일, 401일 때 로그인 화면 이동을 처리합니다.
 * 기능별 API 함수(api/inventory.js 등)는 axios 대신 이 client를 불러서 씁니다.
 */

import axios from 'axios'

import router from '@/router'

import { clearToken, getToken } from './token'

// 백엔드 주소와 기본 설정
const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL, // 백엔드 주소 (.env의 VITE_API_BASE_URL)
  timeout: 30000, // 응답 대기 시간: 캡처 인식(최대 20초)을 고려해 30초
})

// 요청을 보내기 전: 토큰이 있으면 헤더에 붙임
client.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = `Token ${token}` // DRF 토큰 인증 형식
  }
  return config
})

// 응답을 받은 뒤: 에러를 API 명세의 공통 형식으로 정리
client.interceptors.response.use(
  // 성공: 그대로 돌려줌
  (response) => response,

  // 실패: 화면에서 쓰기 쉬운 형태로 바꿔서 돌려줌
  (error) => {
    // 서버가 보낸 {"error": {code, message, fields}}를 꺼냄 (서버 응답이 없으면 연결 오류)
    const apiError = error.response?.data?.error ?? {
      code: 'network_error',
      message: '서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.',
    }

    // 401: 토큰이 없거나 잘못됨 → 토큰 삭제 후 로그인 화면으로 (가려던 주소는 redirect에 저장)
    if (error.response?.status === 401) {
      clearToken()
      const current = router.currentRoute.value
      if (current.name !== 'login') {
        router.push({ name: 'login', query: { redirect: current.fullPath } })
      }
    }

    // 화면에서는 catch로 { status, code, message, fields }를 받음
    return Promise.reject({ status: error.response?.status ?? 0, ...apiError })
  },
)

export default client
