<!--
  점수 내역 화면입니다. (SCR-02, 로그인 필요)
  지난주까지 포함한 내 점수 기록 전체를 최신순으로 20개씩 보여 줍니다.
-->
<template>
  <section class="score-history mx-auto">
    <div class="d-flex align-items-center justify-content-between mb-3">
      <h1 class="h4 fw-bolder mb-0">점수 내역</h1>
      <BaseButton variant="outline" size="sm" :to="{ name: 'mypage' }">마이페이지로</BaseButton>
    </div>

    <div v-if="events.length > 0" class="card mb-3">
      <div class="card-body px-4 py-2">
        <ScoreEventList :events="events" />
      </div>
    </div>

    <!-- 목록 아래 상태: 실패 / 불러오는 중 / 기록 없음 / 더 보기 -->
    <div v-if="errorMessage" class="alert alert-warning" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="loading" class="text-body-secondary text-center py-4" role="status">
      점수 내역을 불러오는 중이에요.
    </p>
    <p v-else-if="events.length === 0" class="text-body-secondary text-center py-5" role="status">
      아직 점수 기록이 없어요
    </p>
    <BaseButton v-else-if="hasNext" variant="outline" size="sm" block @click="load">
      더 보기
    </BaseButton>
  </section>
</template>

<script setup>
import { ref } from 'vue'

import { fetchScoreEvents } from '@/api/scores'
import BaseButton from '@/components/common/BaseButton.vue'
import ScoreEventList from '@/components/score/ScoreEventList.vue'

const events = ref([])
const nextCursor = ref(undefined)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')

load()

async function load() {
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchScoreEvents(nextCursor.value)
    events.value.push(...data.results)
    nextCursor.value = data.next ?? undefined
    hasNext.value = data.has_next
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.score-history {
  max-width: 640px;
}
</style>