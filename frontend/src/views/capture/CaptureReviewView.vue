<!--
  캡처 인식 결과 화면입니다. (INV-01: 읽기 전용, 로그인 필요)
  업로드 후 이동해 오고, 새로고침해도 GET /captures/{id}/로 다시 그립니다.
  TODO(INV-02, #12): 품목별 재료 고르기·제외·구매일 수정 후 저장(confirm) → 이 화면을 확인 화면으로 바꿈
-->
<template>
  <section class="capture-page mx-auto">
    <p v-if="isLoading" class="text-body-secondary text-center py-5" role="status">
      불러오는 중이에요.
    </p>
    <div v-else-if="errorMessage" class="text-center py-5">
      <p class="alert alert-danger" role="alert">{{ errorMessage }}</p>
      <BaseButton variant="outline" :to="{ name: 'fridge' }">내 재료로</BaseButton>
    </div>

    <template v-else>
      <h1 class="h4 fw-bolder mb-1">캡처에서 읽은 재료</h1>
      <p class="text-body-secondary mb-3">
        {{ platformLabel }} · 구매일
        {{ capture.purchase_date ? formatDate(capture.purchase_date) : '확인 필요' }}
      </p>

      <!-- 인식 실패: 다시 시도 -->
      <div v-if="capture.status === 'failed'" class="alert alert-warning">
        <p class="mb-2">{{ capture.error_message }}</p>
        <BaseButton size="sm" :disabled="isRetrying" @click="retry">
          {{ isRetrying ? '다시 읽는 중...' : '다시 시도' }}
        </BaseButton>
      </div>

      <!-- 품목 없음 -->
      <p
        v-else-if="capture.warnings.includes('no_items_found')"
        class="bg-body-tertiary rounded-4 p-3"
      >
        캡처에서 상품을 찾지 못했어요. 결제내역의 상품 목록이 보이게 다시 캡처해 주세요.
      </p>

      <!-- 품목 목록 -->
      <ul v-else class="list-group mb-3">
        <li
          v-for="item in capture.items"
          :key="item.capture_item_id"
          :class="['list-group-item', { 'text-body-secondary': !item.is_food }]"
        >
          <div class="d-flex align-items-center gap-2">
            <span class="flex-grow-1 text-break">{{ item.raw_product_name }}</span>
            <span v-if="!item.is_food" class="badge text-bg-light border">제외</span>
            <span v-else-if="item.predicted_ingredient" class="badge text-bg-success">
              {{ item.predicted_ingredient.group_name }}
            </span>
            <span v-else class="badge text-bg-warning">재료 선택 필요</span>
          </div>
        </li>
      </ul>

      <!-- 원본 캡처 -->
      <details v-if="capture.image_url" class="mb-3">
        <summary class="small text-body-secondary">올린 캡처 보기</summary>
        <img :src="capture.image_url" alt="올린 캡처" class="img-fluid rounded-3 mt-2" />
      </details>

      <div class="d-grid gap-2">
        <!-- #12 전까지 자리만 -->
        <BaseButton disabled>확인하고 저장 (준비 중)</BaseButton>
        <BaseButton variant="outline" :to="{ name: 'fridge' }">내 재료로</BaseButton>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { fetchCapture, retryCapture } from '@/api/captures'
import BaseButton from '@/components/common/BaseButton.vue'
import { formatDate } from '@/utils/format'

const PLATFORM_LABELS = {
  coupang: '쿠팡',
  kurly: '컬리',
  emart: '이마트',
  naver: '네이버',
  other: '기타',
}

const route = useRoute()
const captureId = Number(route.params.id)

const capture = ref(null)
const isLoading = ref(true)
const isRetrying = ref(false)
const errorMessage = ref('')

const platformLabel = computed(() => PLATFORM_LABELS[capture.value?.platform] ?? '구매처 모름')

onMounted(async () => {
  try {
    capture.value = await fetchCapture(captureId)
  } catch (error) {
    errorMessage.value =
      error.status === 404 ? '캡처를 찾을 수 없어요.' : error.message || '불러오지 못했어요.'
  } finally {
    isLoading.value = false
  }
})

async function retry() {
  isRetrying.value = true
  try {
    capture.value = await retryCapture(captureId)
  } catch (error) {
    capture.value = { ...capture.value, error_message: error.message }
  } finally {
    isRetrying.value = false
  }
}
</script>

<style scoped>
.capture-page {
  max-width: 560px;
}
</style>