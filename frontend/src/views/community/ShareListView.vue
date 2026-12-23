<!--
  나눔 게시판 목록 화면입니다. (COM-05, 로그인 필요)
  고른 조건은 주소(?region_code=11110&trade_status=open)에 두어 새로고침해도 남습니다. 지역을 고르지 않으면 내 지역입니다.
-->
<template>
  <section class="community-layout">
    <CommunityHeader :write-link="{ name: 'share-new' }" />

    <div>
      <!-- 조건: 지역 / 거래 상태 / 거래 방식 -->
      <div class="filters">
        <RegionSelect v-model="regionCode" empty-label="전체 지역" class="region" />
        <select v-model="tradeStatus" class="form-select filter" aria-label="거래 상태">
          <option value="">상태 전체</option>
          <option v-for="option in TRADE_STATUSES" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
        <select v-model="shareType" class="form-select filter" aria-label="거래 방식">
          <option value="">방식 전체</option>
          <option v-for="option in SHARE_TYPES" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </div>

      <p v-if="regionRequired && !regionCode" class="alert alert-info small py-2" role="status">
        전체 지역의 글을 보고 있어요. 위에서 지역을 고르면 가까운 나눔 글만 볼 수 있어요.
      </p>

      <ShareList :key="listKey" :fetch-page="fetchPage" />
    </div>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchShares } from '@/api/community'
import RegionSelect from '@/components/common/RegionSelect.vue'
import CommunityHeader from '@/components/community/CommunityHeader.vue'
import ShareList from '@/components/community/ShareList.vue'
import { SHARE_TYPES, TRADE_STATUSES } from '@/utils/share'

const route = useRoute()
const router = useRouter()

const myRegionCode = ref('') // 지역을 고르지 않았을 때 서버가 쓴 지역 (내 활동 지역)
const regionRequired = ref(false) // 활동 지역을 설정하지 않은 사용자인지

// 조건이 바뀌면 목록을 처음부터 다시 그림
const listKey = computed(() => JSON.stringify(route.query))

// 주소의 값을 고치는 입력칸 (비우면 주소에서 뺌)
function queryField(name) {
  return computed({
    get: () => route.query[name] ?? '',
    set: (value) => router.replace({ query: { ...route.query, [name]: value || undefined } }),
  })
}
const tradeStatus = queryField('trade_status')
const shareType = queryField('share_type')

// 지역은 고르지 않은 것(내 지역)과 전체(all)를 구분
const regionCode = computed({
  get: () => {
    if (route.query.region_code === 'all') return ''
    return route.query.region_code ?? myRegionCode.value
  },
  set: (value) => router.replace({ query: { ...route.query, region_code: value || 'all' } }),
})

async function fetchPage(cursor) {
  const data = await fetchShares({ ...route.query, cursor })
  if (!route.query.region_code) myRegionCode.value = data.region?.region_code ?? ''
  regionRequired.value = data.region_required
  return data
}
</script>

<style scoped>
.filters {
  display: flex;
  gap: 8px;
  max-width: 720px;
  margin-bottom: 28px;
}

.region {
  flex: 1;
}

.filter {
  width: 130px;
}

/* 휴대폰 너비: 지역 한 줄, 상태와 방식 한 줄 */
@media (max-width: 767.98px) {
  .filters {
    flex-wrap: wrap;
    margin-bottom: 20px;
  }

  .region {
    flex: 0 0 100%;
  }

  .filter {
    flex: 1;
    width: auto;
  }
}
</style>
