<!--
  커뮤니티 피드 오른쪽의 동네 소식입니다. (넓은 화면에서만 보임)
  나눔 중인 글 3개와 이번 주 랭킹 3위까지 보여 주고, 누르면 해당 화면으로 이동합니다.
  피드를 보는 데 꼭 필요한 내용이 아니라서, 불러오지 못한 칸은 안내 없이 숨깁니다.
-->
<template>
  <aside aria-label="동네 소식">
    <section v-if="shares.length > 0" class="block">
      <div class="block-head">
        <h2>{{ isMyRegion ? '우리 동네 나눔' : '다른 동네 나눔' }}</h2>
        <RouterLink :to="shareLink">더 보기</RouterLink>
      </div>
      <ul class="list-unstyled mb-0">
        <li v-for="post in shares" :key="post.post_id">
          <RouterLink
            :to="{ name: 'post-detail', params: { id: post.post_id } }"
            class="share text-body"
          >
            <img v-if="post.thumbnail_url" :src="post.thumbnail_url" alt="" class="photo" />
            <span v-else class="photo"></span>
            <span class="share-text">
              <span class="share-title">{{ post.title }}</span>
              <span class="small text-body-secondary">
                {{ post.region.sigungu_name }}, {{ findOption(SHARE_TYPES, post.share_type).label }}
              </span>
            </span>
          </RouterLink>
        </li>
      </ul>
    </section>

    <section v-if="ranks.length > 0" class="block">
      <div class="block-head">
        <h2>이번 주 랭킹</h2>
        <RouterLink :to="{ name: 'ranking' }">더 보기</RouterLink>
      </div>
      <ol class="list-unstyled mb-0">
        <li v-for="row in ranks" :key="row.user.id">
          <RouterLink
            :to="{ name: 'user-profile', params: { id: row.user.id } }"
            class="rank text-body"
          >
            <strong class="rank-number">{{ row.rank }}</strong>
            <UserAvatar :user="row.user" size="32px" />
            <span class="text-truncate">{{ row.user.nickname }}</span>
            <strong class="ms-auto text-nowrap">{{ row.score }}점</strong>
          </RouterLink>
        </li>
      </ol>
    </section>
  </aside>
</template>

<script setup>
import { computed, ref } from 'vue'

import { fetchShares } from '@/api/community'
import { fetchRegionRanking } from '@/api/scores'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { SHARE_TYPES, findOption } from '@/utils/share'

const shares = ref([])
const isMyRegion = ref(true) // 내 지역에 나눔 글이 없으면 전체 지역의 글을 보여 줌
const ranks = ref([])

const shareLink = computed(() => ({
  name: 'share',
  query: isMyRegion.value ? {} : { region_code: 'all' },
}))

loadShares()
loadRanks()

async function loadShares() {
  try {
    let data = await fetchShares({ trade_status: 'open' })
    // 활동 지역이 없으면 서버가 처음부터 전체 지역을 보냄
    let isMine = !data.region_required
    if (isMine && data.results.length === 0) {
      data = await fetchShares({ trade_status: 'open', region_code: 'all' })
      isMine = false
    }
    isMyRegion.value = isMine
    shares.value = data.results.slice(0, 3)
  } catch {
    // 이 칸을 그리지 않음
  }
}

async function loadRanks() {
  try {
    const data = await fetchRegionRanking({ week: 'this' })
    ranks.value = data.results.slice(0, 3)
  } catch {
    // 이 칸을 그리지 않음
  }
}
</script>

<style scoped>
.block {
  margin-bottom: 40px;
}

.block-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 8px;
}

.block-head h2 {
  margin: 0;
  font-size: 16px;
}

.block-head a {
  color: var(--color-text-muted);
  font-size: 13px;
}

.share,
.rank {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
}

.photo {
  flex-shrink: 0;
  width: 60px;
  height: 60px;
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
  object-fit: cover;
}

.share-text {
  min-width: 0;
}

.share-title {
  display: block;
  overflow: hidden;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rank-number {
  flex-shrink: 0;
  width: 16px;
}

.share:hover .share-title,
.rank:hover .text-truncate {
  text-decoration: underline;
}
</style>
