<!--
  지역 고르기입니다. 시·도를 고르면 시·군·구 목록이 나옵니다. (COM-05·06)
  시·군·구까지 골라야 v-model이 바뀝니다. (시·도만 고른 동안은 빈 값)

  사용 예: <RegionSelect v-model="regionCode" empty-label="전체 지역" />
-->
<template>
  <div>
    <div class="d-flex gap-2">
      <select
        v-model="sidoName"
        class="form-select"
        aria-label="시·도"
        :disabled="regions.length === 0"
        @change="regionCode = ''"
      >
        <option value="">{{ emptyLabel }}</option>
        <option v-for="sido in regions" :key="sido.sido_name" :value="sido.sido_name">
          {{ sido.sido_name }}
        </option>
      </select>
      <!-- 폼 안에서는 시·도만 고르고 저장할 수 없게 함 -->
      <select
        v-model="regionCode"
        class="form-select"
        aria-label="시·군·구"
        :disabled="!sidoName"
        :required="sidoName !== ''"
      >
        <option value="">시·군·구</option>
        <option v-for="row in sigunguList" :key="row.region_code" :value="row.region_code">
          {{ row.sigungu_name }}
        </option>
      </select>
    </div>
    <p v-if="hasError" class="small text-danger mt-1 mb-0" role="alert">
      지역 목록을 불러오지 못했어요. 화면을 새로 고쳐 주세요.
    </p>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

import { getRegions } from '@/api/regions'

defineProps({
  // 시·도를 고르지 않았을 때의 글자
  emptyLabel: { type: String, default: '시·도' },
})

const regionCode = defineModel({ type: String, required: true })

const regions = ref([])
const sidoName = ref('')
const hasError = ref(false)

const sigunguList = computed(() => {
  for (const sido of regions.value) {
    if (sido.sido_name === sidoName.value) return sido.sigungu
  }
  return []
})

// 밖에서 받은 지역 코드에 맞춰 시·도를 고름 (빈 값이면 지금 고른 시·도를 그대로 둠)
watch([regionCode, regions], () => {
  for (const sido of regions.value) {
    for (const row of sido.sigungu) {
      if (row.region_code === regionCode.value) sidoName.value = sido.sido_name
    }
  }
})

getRegions()
  .then((results) => {
    regions.value = results
  })
  .catch(() => {
    hasError.value = true
  })
</script>
