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

      <!-- 칸별 재료 목록 (확인용, 다음 단계에서 냉장고 그림으로 바꿀 예정) -->
      <div v-else>
        <div v-for="zone in ZONES" :key="zone.key">
          <h2>{{ zone.label }}</h2>

          <!-- 재료가 없는 칸 -->
          <p v-if="groupsByZone[zone.key].length === 0">비어 있어요</p>

          <!-- 재료가 있는 칸 -->
          <ul v-else>
            <li v-for="group in groupsByZone[zone.key]" :key="group.ingredient.ingredient_id">
              <IngredientIcon :name="group.ingredient.ingredient_name" size="sm" />
              {{ group.ingredient.ingredient_name }} ·
              {{
                group.items.length > 1 ? `${group.items.length}건` : group.items[0].quantity.text
              }}
              ·
              {{ getExpiryBadge(group.items[0].expiry).text }}
            </li>
          </ul>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'

import { fetchInventory } from '@/api/inventory'
import { getExpiryBadge } from '@/utils/expiry'
import IngredientIcon from '@/components/common/IngredientIcon.vue'

// 냉장고 칸 (화면에 그리는 순서, API의 zone 값과 화면 이름)
const ZONES = [
  { key: 'freezer', label: '냉동' },
  { key: 'fridge_shelf', label: '냉장 선반' },
  { key: 'vegetable', label: '채소칸' },
  { key: 'door', label: '도어' },
  { key: 'room_shelf', label: '실온 선반' },
]

// 화면 상태
const summary = ref(null)
const items = ref([])
const isLoading = ref(true)
const errorMessage = ref('')

// 칸별 재고 목록 { freezer: [...], fridge_shelf: [...], ... }
const itemsByZone = computed(() => {
  // 모든 칸을 빈 배열로 준비 (재료가 없는 칸도 화면에 보이게)
  const result = {}
  for (const zone of ZONES) {
    result[zone.key] = []
  }

  // 재고를 자기 칸에 넣기
  for (const item of items.value) {
    result[item.zone].push(item)
  }

  return result
})

// 한 칸의 재고를 같은 재료끼리 묶기 -> [{ ingredient, items: [...] }, ...]
// 서버가 소비기한 빠른 순으로 주므로 각 묶음의 items[0]이 가장 빠른 건
function groupByIngredient(zoneItems) {
  const groups = [] // 화면에 보여 줄 순서
  const groupById = {} // 재료 ID -> 묶음 (이미 만든 묶음을 찾기 위해)

  for (const item of zoneItems) {
    const id = item.ingredient.ingredient_id

    // 이 재료의 묶음이 아직 없으면 새로 만듦
    if (!groupById[id]) {
      const group = { ingredient: item.ingredient, items: [] }
      groupById[id] = group
      groups.push(group)
    }

    // 묶음에 재고 넣기
    groupById[id].items.push(item)
  }

  return groups
}

// 칸별 재료 묶음 { freezer: [묶음...], fridge_shelf: [묶음...], ... }
const groupsByZone = computed(() => {
  const result = {}
  for (const zone of ZONES) {
    result[zone.key] = groupByIngredient(itemsByZone.value[zone.key])
  }
  return result
})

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
