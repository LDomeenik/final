/*
 * 화면 아래에 잠깐 떴다 사라지는 알림(토스트)의 상태를 관리하는 파일입니다.
 * 어느 화면에서든 useToastStore()로 불러서 show()를 호출하면 토스트가 뜹니다.
 * 화면에 그리는 부분은 components/common/AppToast.vue가 담당합니다.
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'

// 토스트가 떠 있는 시간 (밀리초)
const DURATION = 3000 // 기본 3초
const DURATION_WITH_ACTION = 5000 // 취소 버튼이 있으면 누를 시간을 주기 위해 5초

export const useToastStore = defineStore('toast', () => {
  // 지금 떠 있는 토스트 (없으면 null)
  // { id, message, type, action: { label, onClick } | null }
  const current = ref(null)

  // 사라지게 하는 타이머 (새 토스트가 뜨면 이전 타이머는 취소)
  let timer = null

  // 토스트 띄우기 (이미 떠 있으면 새 내용으로 바뀜)
  // type: info(기본, 진한 회색) | success(초록, 점수 +) | warning(오렌지, 점수 -·폐기)
  function show(message, { type = 'info', action = null } = {}) {
    clearTimeout(timer)
    current.value = { id: Date.now(), message, type, action }
    timer = setTimeout(hide, action ? DURATION_WITH_ACTION : DURATION)
  }

  // 토스트 닫기
  function hide() {
    clearTimeout(timer)
    current.value = null
  }

  // 토스트 안의 버튼(예: 취소)을 눌렀을 때: 연결된 동작 실행 후 닫기
  function runAction() {
    current.value?.action?.onClick()
    hide()
  }

  return { current, show, hide, runAction }
})
