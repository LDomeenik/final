<!--
  냉장고 화면입니다. 재고 목록을 불러와 요약과 함께 보여줍니다.
  TODO(INV-04): 냉장고 그림(칸별 배치·같은 재료 묶기)으로 바꾸기
-->
<template>
  <section>
    <h1>내 냉장고</h1>

    <!-- 불러오는 중 -->
    <p v-if="isLoading">냉장고를 불러오는 중이에요.</p>

    <!-- 실패: 문구 + 다시 시도 -->
    <div v-else-if="errorMessage">
      <p>{{ errorMessage }}</p>
      <button type="button" @click="load">다시 시도</button>
    </div>

    <!-- 성공 -->
    <div v-else>
      <p>
        재료 {{ summary.total_count }}개 · 임박 {{ summary.expiring_count }}개 · 확인 필요
        {{ summary.check_needed_count }}개
      </p>

      <!-- 빈 냉장고 -->
      <p v-if="items.length === 0">냉장고가 아직 비어 있어요.</p>

      <!-- 재료 목록 (확인용, 다음 단계에서 냉장고 그림으로 바꿀 예정) -->
      <ul v-else>
        <li v-for="item in items" :key="item.item_id">
          {{ item.ingredient.ingredient_name }} · {{ item.zone }} · {{ item.quantity.text }} ·
          {{ getExpiryBadge(item.expiry).text }}
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'

import { fetchInventory } from '@/api/inventory'
import { getExpiryBadge } from '@/utils/expiry'

// 화면 상태
const summary = ref(null)
const items = ref([])
const isLoading = ref(true)
const errorMessage = ref('')

// 냉장고 목록 불러오기 (처음 열 때, "다시 시도"를 누를 때)
async function load() {
  isLoading.value = true
  errorMessage.value = ''

  try {
    const data = await fetchInventory()
    summary.value = data.summary
    items.value = data.results
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    isLoading.value = false
  }
}

onMounted(load)
</script>
