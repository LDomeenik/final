/*
 * 로그인 상태(access 토큰)를 관리하는 파일입니다.
 * access는 새로고침하면 사라지는 메모리에만 두고, 필요하면 refresh로 다시 받습니다. (API 명세 0.1)
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useAuthStore = defineStore('auth', () => {
  // API 요청에 붙이는 access 토큰 (없으면 null)
  const access = ref(null)

  return { access }
})
