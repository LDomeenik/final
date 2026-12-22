<!--
  나눔 글 작성·수정 화면입니다. (COM-06, 로그인 필요)
  - 작성: /community/new/share (내 재료의 "나눔하기"에서 오면 ?group_id=3 으로 재료와 제목을 미리 채움)
  - 수정: /community/posts/3/edit-share (연결한 재료는 바꿀 수 없음)
-->
<template>
  <section class="share-form mx-auto">
    <PostTypeTabs v-if="!isEdit" />
    <h1 class="h4 fw-bolder mb-3">{{ isEdit ? '나눔 글 수정' : '나눔·교환 글쓰기' }}</h1>

    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      불러오는 중이에요.
    </p>
    <template v-else-if="loadError">
      <p class="alert alert-warning" role="alert">{{ loadError }}</p>
      <BaseButton variant="outline" :to="{ name: 'share' }">나눔 목록으로</BaseButton>
    </template>

    <form v-else class="card" @submit.prevent="submit">
      <div class="card-body d-grid gap-4 p-4">
        <p class="alert alert-info small py-2 mb-0">나눔 글은 비공개 계정이어도 모두에게 보여요.</p>

        <!-- 연결할 내 재료 (작성할 때만) -->
        <div v-if="!isEdit">
          <label for="share-item" class="form-label">나눌 재료 (선택)</label>
          <select
            id="share-item"
            v-model="itemId"
            class="form-select"
            aria-describedby="share-item-help"
          >
            <option :value="null">연결 안 함</option>
            <option v-for="item in items" :key="item.item_id" :value="item.item_id">
              {{ item.ingredient.ingredient_name }} · {{ item.purchase_date }}에 넣음
            </option>
          </select>
          <p id="share-item-help" class="small text-body-secondary mt-1 mb-0">
            {{ itemHelp }}
          </p>
        </div>

        <div>
          <label for="share-title" class="form-label">제목</label>
          <input
            id="share-title"
            v-model="title"
            class="form-control"
            maxlength="50"
            placeholder="예: 두부 나눔해요"
          />
          <p v-if="fieldErrors.title" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.title[0] }}
          </p>
        </div>

        <fieldset>
          <legend class="form-label">거래 방식</legend>
          <div class="d-flex gap-4">
            <div v-for="option in SHARE_TYPES" :key="option.value" class="form-check">
              <input
                :id="`share-type-${option.value}`"
                v-model="shareType"
                class="form-check-input"
                type="radio"
                name="share-type"
                :value="option.value"
              />
              <label class="form-check-label" :for="`share-type-${option.value}`">
                {{ option.label }}
              </label>
            </div>
          </div>
        </fieldset>

        <fieldset>
          <legend class="form-label">거래 지역</legend>
          <RegionSelect v-model="regionCode" />
          <p v-if="fieldErrors.region_code" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.region_code[0] }}
          </p>
        </fieldset>

        <div>
          <p class="form-label">사진 (선택)</p>
          <ImagePicker v-model="images" @busy="isUploading = $event" />
          <p v-if="imageError" class="small text-danger mb-0" role="alert">{{ imageError }}</p>
        </div>

        <div>
          <label for="share-content" class="form-label">본문</label>
          <textarea
            id="share-content"
            v-model="content"
            class="form-control"
            rows="5"
            :maxlength="CONTENT_MAX_LENGTH"
            placeholder="양과 상태, 만날 장소와 시간을 적어 주세요"
          ></textarea>
          <p class="small text-body-secondary text-end mb-0">
            {{ content.length }}/{{ CONTENT_MAX_LENGTH }}
          </p>
          <p v-if="fieldErrors.content" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.content[0] }}
          </p>
        </div>

        <p v-if="errorMessage" class="alert alert-danger mb-0" role="alert">{{ errorMessage }}</p>

        <div class="d-flex justify-content-end gap-2">
          <BaseButton variant="outline" :to="cancelLink" :disabled="saving">취소</BaseButton>
          <BaseButton type="submit" :disabled="!canSubmit">{{ submitLabel }}</BaseButton>
        </div>
      </div>
    </form>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { loadMe } from '@/api/auth'
import { createShare, fetchPost, updatePost } from '@/api/community'
import { fetchInventory } from '@/api/inventory'
import BaseButton from '@/components/common/BaseButton.vue'
import RegionSelect from '@/components/common/RegionSelect.vue'
import ImagePicker from '@/components/community/ImagePicker.vue'
import PostTypeTabs from '@/components/community/PostTypeTabs.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import { SHARE_TYPES } from '@/utils/share'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const toast = useToastStore()

// 서버와 같은 기준 (서버도 한 번 더 확인)
const CONTENT_MAX_LENGTH = 2000

const items = ref([]) // 연결할 수 있는 내 재료 (나눔 중인 재료 제외)
const itemsFailed = ref(false)
const itemId = ref(null)
const title = ref('')
const shareType = ref('give')
const regionCode = ref('')
const images = ref([]) // [{ image_path, url }]
const content = ref('')

const loading = ref(false)
const loadError = ref('')
const isUploading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const fieldErrors = ref({}) // 서버가 보낸 입력값 오류 { title: ['...'] }

const isEdit = computed(() => route.name === 'share-edit')

const canSubmit = computed(
  () =>
    title.value.trim() !== '' &&
    content.value.trim() !== '' &&
    regionCode.value !== '' &&
    !isUploading.value &&
    !saving.value,
)

const submitLabel = computed(() => {
  if (saving.value) return '저장하는 중...'
  return isEdit.value ? '수정하기' : '올리기'
})

const cancelLink = computed(() => {
  if (isEdit.value) return { name: 'post-detail', params: { id: route.params.id } }
  return { name: 'share' }
})

const itemHelp = computed(() => {
  if (itemsFailed.value) return '내 재료를 불러오지 못했어요. 연결하지 않고도 글을 올릴 수 있어요.'
  if (items.value.length === 0) return '연결할 수 있는 재료가 없어요.'
  return '거래를 완료하면 내 재료에서 빠지고 점수를 받아요. 올린 뒤에는 바꿀 수 없어요.'
})

// 사진 오류는 목록 전체(image_paths)나 한 장(image_paths.0)에 붙어서 옴
const imageError = computed(() => {
  for (const [field, messages] of Object.entries(fieldErrors.value)) {
    if (field.startsWith('image_paths')) return messages[0]
  }
  return ''
})

// 재료를 고르면 제목을 채움 (직접 쓴 제목은 바꾸지 않음)
let filledTitle = ''
watch(itemId, (id) => {
  if (title.value !== filledTitle) return
  filledTitle = ''
  for (const item of items.value) {
    if (item.item_id === id) filledTitle = `${item.ingredient.ingredient_name} 나눔해요`
  }
  title.value = filledTitle
})

// 작성 화면과 수정 화면이 같은 컴포넌트라, 주소가 바뀌면 처음부터 다시 준비 (처음 열 때 포함)
watch(() => route.fullPath, prepare, { immediate: true })

async function prepare() {
  if (route.name !== 'share-new' && route.name !== 'share-edit') return

  const path = route.fullPath
  filledTitle = ''
  itemId.value = null
  title.value = ''
  shareType.value = 'give'
  regionCode.value = ''
  images.value = []
  content.value = ''
  loadError.value = ''
  errorMessage.value = ''
  fieldErrors.value = {}

  loading.value = true
  try {
    if (isEdit.value) await loadPost(path)
    else await loadDefaults(path)
  } catch (error) {
    if (path === route.fullPath) loadError.value = error.message
  } finally {
    if (path === route.fullPath) loading.value = false
  }
}

async function loadPost(path) {
  const post = await fetchPost(route.params.id)
  if (path !== route.fullPath) return
  if (!post.is_mine || !post.share) {
    loadError.value = '내가 쓴 나눔 글만 수정할 수 있어요.'
    return
  }
  title.value = post.share.title
  shareType.value = post.share.share_type
  regionCode.value = post.share.region.region_code
  images.value = post.images
  content.value = post.content
}

// 내 활동 지역과 재료를 불러오고, 주소의 group_id에 맞는 재료를 미리 고름
async function loadDefaults(path) {
  await loadMe()
  if (path !== route.fullPath) return
  regionCode.value = auth.user.region?.region_code ?? ''

  items.value = []
  itemsFailed.value = false
  try {
    const data = await fetchInventory()
    if (path !== route.fullPath) return
    for (const item of data.results) {
      if (!item.is_sharing) items.value.push(item)
    }
  } catch {
    itemsFailed.value = true
  }

  for (const item of items.value) {
    if (String(item.ingredient.group_id) === route.query.group_id) {
      itemId.value = item.item_id
      break // 여러 건이면 가장 오래된 건 (서버가 오래된 순으로 줌)
    }
  }
}

async function submit() {
  if (!canSubmit.value) return

  const imagePaths = []
  for (const image of images.value) {
    imagePaths.push(image.image_path)
  }
  const body = {
    title: title.value,
    share_type: shareType.value,
    region_code: regionCode.value,
    image_paths: imagePaths,
    content: content.value,
  }

  saving.value = true
  errorMessage.value = ''
  fieldErrors.value = {}
  try {
    let post
    if (isEdit.value) {
      post = await updatePost(route.params.id, body)
      toast.show('글을 수정했어요', { type: 'success' })
    } else {
      body.item_id = itemId.value
      post = await createShare(body)
      toast.show('글을 올렸어요', { type: 'success' })
    }
    // 뒤로 가기로 작성 화면에 돌아와 두 번 올리지 않게 주소를 바꿔치기
    router.replace({ name: 'post-detail', params: { id: post.post_id } })
  } catch (error) {
    if (error.fields) {
      fieldErrors.value = error.fields
    } else {
      errorMessage.value = error.message
    }
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.share-form {
  max-width: 640px;
}
</style>
