/*
 * 장보기 메모를 보관하는 파일입니다. (REC-08)
 * 장보기 탭, 탭의 개수, 요리 완료·추천 화면의 "장보기에 담기" 버튼이 같은 목록을 봅니다.
 * 목록을 바꾼 뒤에는 서버에서 다시 받아 맞춥니다. (최근에 다 쓴 재료도 함께 바뀌기 때문)
 */

import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

import {
  createShoppingMemo,
  deleteShoppingMemo,
  fetchShoppingMemos,
  updateShoppingMemo,
} from '@/api/shopping'
import { useAuthStore } from '@/stores/auth'

export const useShoppingStore = defineStore('shopping', () => {
  const auth = useAuthStore()

  // GET /shopping-memos/ 응답 { todo, done, rebuy_groups } (아직 받지 않았으면 null)
  const data = ref(null)

  // 살 것에 있는 재료 그룹 번호
  const todoGroupIds = computed(() => new Set(data.value?.todo.map((memo) => memo.group_id)))

  // 마지막 요청 번호 (연달아 눌렀을 때 늦게 온 옛 목록과, 로그아웃 뒤에 온 응답을 버림)
  let lastRequest = 0

  async function load() {
    lastRequest += 1
    const thisRequest = lastRequest
    const response = await fetchShoppingMemos()
    if (thisRequest === lastRequest) data.value = response
  }

  // 아직 받지 않았을 때만 받음 (버튼이 여러 개인 화면에서도 요청은 한 번, 실패해도 알리지 않음)
  let firstLoad = null
  function loadOnce() {
    if (data.value || firstLoad) return
    firstLoad = load()
      .catch(() => {})
      .finally(() => {
        firstLoad = null
      })
  }

  // 바꾸기 공통: 요청 → 목록 다시 받기 (바꾸기는 됐으므로, 다시 받기에 실패해도 오류로 보지 않음)
  async function change(request) {
    try {
      return await request()
    } finally {
      await load().catch(() => {})
    }
  }

  // 살 것에 담기 (body: { group_id } 또는 { name })
  function add(body) {
    return change(() => createShoppingMemo(body))
  }

  // 샀음 표시·해제
  function setDone(memo, isDone) {
    return change(() => updateShoppingMemo(memo.memo_id, isDone))
  }

  function remove(memo) {
    return change(() => deleteShoppingMemo(memo.memo_id))
  }

  // 로그아웃하면 비움 (다음에 로그인한 사람에게 남의 메모가 보이지 않게)
  watch(
    () => auth.access,
    (access) => {
      if (access) return
      lastRequest += 1
      data.value = null
    },
  )

  return { data, todoGroupIds, load, loadOnce, add, setDone, remove }
})
