/*
 * 레시피 추천(REC-01) 결과를 보관하는 파일입니다.
 * 추천은 받는 데 3~5초(최대 15초)가 걸려서, 상세를 보고 돌아왔을 때 다시 부르지 않고 같은 카드를 보여 줍니다.
 * 새로고침하면 사라지고, "이 재료로 추천받기"를 다시 누르거나 로그아웃하면 비웁니다.
 */

import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

import { createRecommendation } from '@/api/recipes'
import { useAuthStore } from '@/stores/auth'

export const useRecommendationStore = defineStore('recommendation', () => {
  const auth = useAuthStore()

  // POST /recommendations/ 응답 (아직 받지 않았으면 null)
  const result = ref(null)
  const isLoading = ref(false)
  const isFailed = ref(false) // 마지막 요청이 실패했는지
  const isSearching = ref(false) // 한 문장 요청을 기다리는 중인지
  const notice = ref('') // 한 문장 요청의 안내 (요리와 관계없는 요청, 횟수 초과 등)

  // 마지막 요청 번호 (기다리는 동안 비웠으면 늦게 온 응답을 버림)
  let lastRequest = 0

  // trigger: home(자동 추천) | refresh(새로 추천 받기) | query(한 문장 요청, params.query에 문장)
  //   | ingredient(고른 재료로 추천, params.group_ids에 재료 그룹 번호)
  // 실패하거나 요리와 관계없는 요청이면 전에 받은 추천은 그대로 둠
  async function load(trigger, params) {
    lastRequest += 1
    const thisRequest = lastRequest
    isLoading.value = true
    isFailed.value = false
    isSearching.value = trigger === 'query'
    notice.value = ''

    try {
      const data = await createRecommendation(trigger, params)
      if (thisRequest !== lastRequest) return
      if (data.status === 'off_topic') {
        notice.value = '요리 요청을 입력해 주세요'
      } else {
        result.value = data
      }
    } catch (error) {
      if (thisRequest !== lastRequest) return
      isFailed.value = true
      if (trigger === 'query') notice.value = error.message
    } finally {
      if (thisRequest === lastRequest) {
        isLoading.value = false
        isSearching.value = false
      }
    }
  }

  // 보관한 추천 비우기 (다음에 추천 모달을 열 때 새로 받음)
  function clear() {
    lastRequest += 1
    result.value = null
    isLoading.value = false
    isFailed.value = false
    isSearching.value = false
    notice.value = ''
  }

  // 로그아웃하면 비움 (다음에 로그인한 사람에게 남의 추천이 보이지 않게)
  watch(
    () => auth.access,
    (access) => {
      if (!access) clear()
    },
  )

  return { result, isLoading, isFailed, isSearching, notice, load, clear }
})
