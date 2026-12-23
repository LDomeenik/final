<!--
  레시피 공유 버튼과 공유 창입니다. (REC-09)
  - 위: 나를 팔로우하는 사람을 골라 보내기 (받는 사람에게 알림이 감, 로그인 필요)
  - 아래: 링크 복사, 카카오톡, 이메일 등 앱 밖으로 보내기 (비회원도 사용)
  사람을 고르면 아래쪽이 "보내기" 버튼으로 바뀝니다.
  카카오톡은 VITE_KAKAO_JS_KEY가 있을 때, "더 보기"는 브라우저가 기기의 공유 기능을 지원할 때만 보입니다.
  사용: <RecipeShareButton :recipe="recipe" />
-->
<template>
  <BaseButton variant="outline" size="lg" @click="open">공유하기</BaseButton>

  <BaseModal :open="isOpen" title="공유" :closable="!isSending" @close="isOpen = false">
    <!-- 앱 안의 사람에게 보내기 -->
    <div v-if="isMember" class="people-area">
      <label class="search-box">
        <img :src="searchIcon" alt="" />
        <input
          v-model.trim="keyword"
          type="search"
          class="form-control"
          placeholder="검색"
          aria-label="닉네임으로 찾기"
        />
      </label>

      <ul v-if="shownPeople.length > 0" class="people list-unstyled mb-0">
        <li v-for="person in shownPeople" :key="person.id">
          <button
            type="button"
            class="person"
            :aria-pressed="selectedIds.includes(person.id)"
            :disabled="person.is_sent || isSending"
            @click="toggle(person.id)"
          >
            <span class="person-photo">
              <UserAvatar :user="person" size="64px" />
              <span v-if="selectedIds.includes(person.id)" class="person-check">
                <img :src="checkIcon" alt="" />
              </span>
            </span>
            <span class="person-name">{{ person.nickname }}</span>
            <span v-if="person.is_sent" class="small text-body-secondary">보냄</span>
          </button>
        </li>
      </ul>
      <p v-else class="people-empty" role="status">{{ emptyText }}</p>
    </div>
    <p v-else class="people-empty">
      <span>
        <RouterLink :to="{ name: 'login', query: { redirect: route.fullPath } }">로그인</RouterLink
        >하면 나를 팔로우하는 사람에게 바로 보낼 수 있어요.
      </span>
    </p>

    <!-- 사람을 골랐으면 보내기, 아니면 앱 밖으로 보내는 방법 -->
    <div class="share-footer">
      <BaseButton v-if="selectedIds.length > 0" size="lg" block :disabled="isSending" @click="send">
        {{ isSending ? '보내는 중…' : `${selectedIds.length}명에게 보내기` }}
      </BaseButton>
      <ul v-else class="channels list-unstyled mb-0">
        <li v-for="channel in channels" :key="channel.label">
          <a
            v-if="channel.href"
            :href="channel.href"
            :target="channel.isNewTab ? '_blank' : undefined"
            :rel="channel.isNewTab ? 'noopener noreferrer' : undefined"
            class="channel"
          >
            <span class="channel-icon"><img :src="channel.icon" alt="" /></span>
            {{ channel.label }}
          </a>
          <button
            v-else
            type="button"
            class="channel"
            :disabled="channel.isDisabled"
            @click="channel.action"
          >
            <span class="channel-icon"><img :src="channel.icon" alt="" /></span>
            {{ channel.label }}
          </button>
        </li>
      </ul>
    </div>
  </BaseModal>
</template>

<script setup>
import kakaoIcon from 'bootstrap-icons/icons/chat-fill.svg'
import checkIcon from 'bootstrap-icons/icons/check-lg.svg'
import mailIcon from 'bootstrap-icons/icons/envelope.svg'
import facebookIcon from 'bootstrap-icons/icons/facebook.svg'
import linkIcon from 'bootstrap-icons/icons/link-45deg.svg'
import searchIcon from 'bootstrap-icons/icons/search.svg'
import threadsIcon from 'bootstrap-icons/icons/threads.svg'
import moreIcon from 'bootstrap-icons/icons/three-dots.svg'
import xIcon from 'bootstrap-icons/icons/twitter-x.svg'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchShareTargets, shareRecipe } from '@/api/recipes'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import {
  getMailLink,
  getSocialLinks,
  hasKakaoKey,
  loadKakao,
  shareToKakao,
} from '@/utils/recipeShare'

const props = defineProps({
  // GET /recipes/{id}/ 응답
  recipe: { type: Object, required: true },
})

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const toast = useToastStore()

const isOpen = ref(false)
const isMember = computed(() => auth.user !== null)

// 앱 안의 사람에게 보내기
const people = ref([]) // [{ id, nickname, profile_image_url, is_sent }]
const isLoading = ref(false)
const loadError = ref('')
const keyword = ref('')
const selectedIds = ref([])
const isSending = ref(false)

// 앱 밖으로 보내기
const isKakaoReady = ref(false)

const shownPeople = computed(() =>
  people.value.filter(({ nickname }) =>
    nickname.toLowerCase().includes(keyword.value.toLowerCase()),
  ),
)
const emptyText = computed(() => {
  if (isLoading.value) return '불러오는 중이에요.'
  if (loadError.value) return loadError.value
  if (keyword.value) return '찾는 사람이 없어요.'
  return '아직 나를 팔로우하는 사람이 없어요.'
})

// 보낼 내용 (지금 주소에는 내 추천 번호가 붙어 있을 수 있어서, 레시피 번호로 주소를 새로 만듦)
const content = computed(() => {
  const { recipe } = props
  const path = router.resolve({ name: 'recipe-detail', params: { id: recipe.recipe_id } }).href
  const names = recipe.ingredients.map((item) => item.ingredient_name)
  const summary =
    names.slice(0, 5).join(', ') + (names.length > 5 ? ` 외 ${names.length - 5}개` : '')
  return {
    title: recipe.recipe_name,
    description: summary ? `재료: ${summary}` : '레시피를 확인해 보세요.',
    url: window.location.origin + path,
    imageUrl: recipe.image_url,
  }
})

// 아래 아이콘 줄 (href가 있으면 링크, 없으면 action을 부르는 버튼)
const channels = computed(() => {
  const social = getSocialLinks(content.value)
  const list = [{ label: '링크 복사', icon: linkIcon, action: copy }]
  if (hasKakaoKey) {
    list.push({
      label: '카카오톡',
      icon: kakaoIcon,
      action: sendKakao,
      isDisabled: !isKakaoReady.value,
    })
  }
  list.push(
    { label: '이메일', icon: mailIcon, href: getMailLink(content.value) },
    { label: 'Facebook', icon: facebookIcon, href: social.facebook, isNewTab: true },
    { label: 'Threads', icon: threadsIcon, href: social.threads, isNewTab: true },
    { label: 'X', icon: xIcon, href: social.x, isNewTab: true },
  )
  if (typeof navigator.share === 'function') {
    list.push({ label: '더 보기', icon: moreIcon, action: shareNatively })
  }
  return list
})

function open() {
  isOpen.value = true
  keyword.value = ''
  selectedIds.value = []
  loadPeople()
  prepareKakao()
}

async function loadPeople() {
  if (!isMember.value) return
  isLoading.value = true
  loadError.value = ''
  try {
    people.value = await fetchShareTargets(props.recipe.recipe_id)
  } catch (error) {
    loadError.value = error.message
  } finally {
    isLoading.value = false
  }
}

// 카카오 SDK는 창을 열 때 미리 불러옴 (누른 뒤에 불러오면 브라우저가 새 창을 막을 수 있음)
async function prepareKakao() {
  if (!hasKakaoKey || isKakaoReady.value) return
  try {
    await loadKakao()
    isKakaoReady.value = true
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  }
}

function toggle(id) {
  selectedIds.value = selectedIds.value.includes(id)
    ? selectedIds.value.filter((selected) => selected !== id)
    : [...selectedIds.value, id]
}

async function send() {
  isSending.value = true
  try {
    const count = await shareRecipe(props.recipe.recipe_id, selectedIds.value)
    toast.show(`${count}명에게 레시피를 보냈어요.`, { type: 'success' })
    isOpen.value = false
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    isSending.value = false
  }
}

async function copy() {
  try {
    await navigator.clipboard.writeText(content.value.url)
    toast.show('레시피 링크를 복사했어요.', { type: 'success' })
  } catch {
    toast.show('복사하지 못했어요. 주소창의 주소를 복사해 주세요.', { type: 'warning' })
  }
}

function sendKakao() {
  try {
    shareToKakao(content.value)
  } catch {
    toast.show('카카오톡으로 보내지 못했어요. 링크를 복사해서 보내 주세요.', { type: 'warning' })
  }
}

async function shareNatively() {
  const { title, description, url } = content.value
  try {
    await navigator.share({ title, text: description, url })
  } catch (error) {
    // 사용자가 공유 창을 그냥 닫은 경우는 알리지 않음
    if (error.name !== 'AbortError') toast.show('공유하지 못했어요.', { type: 'warning' })
  }
}
</script>

<style scoped>
.search-box {
  position: relative;
  display: block;
  margin-bottom: 16px;
}

.search-box img {
  position: absolute;
  top: 50%;
  left: 16px;
  width: 16px;
  opacity: 0.6;
  transform: translateY(-50%);
}

.search-box .form-control {
  padding-left: 42px;
}

/* 사람 목록: 많으면 이 안에서만 스크롤 */
.people {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  align-content: start;
  gap: 16px 8px;
  height: 230px;
  overflow-y: auto;
}

.people-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 230px;
  margin: 0;
  color: var(--color-text-muted);
  text-align: center;
}

.person,
.channel {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  padding: 4px;
  border: 0;
  background: none;
  color: inherit;
  text-decoration: none;
}

.person:disabled,
.channel:disabled {
  opacity: 0.5;
}

.person-photo {
  position: relative;
  margin-bottom: 6px;
}

.person-check {
  position: absolute;
  right: -4px;
  bottom: -4px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border: 2px solid var(--color-surface);
  border-radius: 50%;
  background: var(--color-primary);
}

.person-check img {
  width: 14px;
  filter: invert(1); /* 검은 아이콘을 흰색으로 */
}

.person-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 아래 영역: 아이콘 줄과 보내기 버튼이 바뀌어도 창 높이가 그대로 */
.share-footer {
  display: flex;
  align-items: center;
  min-height: 108px;
  margin-top: 16px;
  border-top: 1px solid var(--color-border);
}

/* 아이콘이 많으면 옆으로 밀어서 봄 */
.channels {
  display: flex;
  width: 100%;
  padding-top: 14px;
  overflow-x: auto;
}

.channels li {
  flex: 1 0 60px;
}

.channel {
  gap: 6px;
  padding: 4px 0;
  font-size: 12px;
  white-space: nowrap;
}

.channel-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: var(--color-surface-muted);
}

.channel:not(:disabled):hover .channel-icon {
  background: var(--color-primary-soft);
}

.channel-icon img {
  width: 22px;
  height: 22px;
}
</style>
