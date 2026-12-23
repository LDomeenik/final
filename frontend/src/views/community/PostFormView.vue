<!--
  자랑 글 작성·수정 화면입니다. (COM-02, 로그인 필요)
  - 작성: /community/new (최근 7일의 요리 완료 기록을 골라 연결, 요리 완료 화면에서 오면 ?completion_id=3 으로 미리 고름)
  - 수정: /community/posts/3/edit (본문·사진·뱃지 태그만 바꿀 수 있고, 완료 기록 연결은 그대로)
-->
<template>
  <section class="post-form mx-auto">
    <PostTypeTabs v-if="!isEdit" />
    <h1 class="h4 fw-bolder mb-3">{{ isEdit ? '자랑 글 수정' : '요리 자랑하기' }}</h1>

    <!-- 수정: 기존 글 불러오는 중 / 실패 -->
    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      글을 불러오는 중이에요.
    </p>
    <template v-else-if="loadError">
      <p class="alert alert-warning" role="alert">{{ loadError }}</p>
      <BaseButton variant="outline" :to="{ name: 'community' }">피드로</BaseButton>
    </template>

    <form v-else class="card" @submit.prevent="submit">
      <div class="card-body d-grid gap-4">
        <!-- 연결할 요리 완료 기록 (작성할 때만) -->
        <div v-if="!isEdit">
          <label for="post-completion" class="form-label">완료한 요리 (선택)</label>
          <select
            id="post-completion"
            v-model="completionId"
            class="form-select"
            :disabled="completions.length === 0"
            aria-describedby="post-completion-help"
          >
            <option :value="null">연결 안 함</option>
            <option
              v-for="completion in completions"
              :key="completion.completion_id"
              :value="completion.completion_id"
            >
              {{ completionLabel(completion) }}
            </option>
          </select>
          <p id="post-completion-help" class="small text-body-secondary mt-1 mb-0" role="status">
            {{ completionHelp }}
          </p>
          <p v-if="fieldErrors.completion_id" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.completion_id[0] }}
          </p>
        </div>

        <div>
          <p class="form-label">사진</p>
          <ImagePicker v-model="images" @busy="isUploading = $event" />
          <p v-if="imageError" class="small text-danger mb-0" role="alert">{{ imageError }}</p>
        </div>

        <div>
          <label for="post-content" class="form-label">본문</label>
          <textarea
            id="post-content"
            v-model="content"
            class="form-control"
            rows="6"
            :maxlength="CONTENT_MAX_LENGTH"
            placeholder="어떤 재료로 만들었는지, 맛은 어땠는지 들려주세요"
          ></textarea>
          <p class="small text-body-secondary text-end mb-0">
            {{ content.length }}/{{ CONTENT_MAX_LENGTH }}
          </p>
          <p v-if="fieldErrors.content" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.content[0] }}
          </p>
        </div>

        <BadgeTagPicker
          v-model="badgeCodes"
          :suggested="completionBadgeCodes"
          :error="fieldErrors.badge_codes?.[0]"
        />

        <p v-if="errorMessage" class="alert alert-danger mb-0" role="alert">{{ errorMessage }}</p>

        <div class="d-flex align-items-center justify-content-end gap-2">
          <!-- 올리기 버튼이 잠긴 이유 -->
          <span v-if="missingText" class="small text-body-secondary me-auto" role="status">
            {{ missingText }}
          </span>
          <BaseButton variant="outline" :to="cancelLink" :disabled="saving">취소</BaseButton>
          <BaseButton type="submit" :disabled="!canSubmit">
            {{ submitLabel }}
          </BaseButton>
        </div>
      </div>
    </form>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { createBrag, fetchLinkableCompletions, fetchPost, updatePost } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import BadgeTagPicker from '@/components/community/BadgeTagPicker.vue'
import ImagePicker from '@/components/community/ImagePicker.vue'
import PostTypeTabs from '@/components/community/PostTypeTabs.vue'
import { useToastStore } from '@/stores/toast'
import { earnedBadgeText } from '@/utils/badge'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

// 서버와 같은 기준 (서버도 한 번 더 확인)
const CONTENT_MAX_LENGTH = 2000

const images = ref([]) // [{ image_path, url }]
const content = ref('')
const completionId = ref(null)
const completions = ref([]) // 고를 수 있는 완료 기록
const badgeCodes = ref([]) // 태그로 붙일 뱃지
const completionState = ref('loading') // loading / ready / failed

const loading = ref(false)
const loadError = ref('')
const isUploading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const fieldErrors = ref({}) // 서버가 보낸 입력값 오류 { content: ['...'] }

const isEdit = computed(() => route.name === 'post-edit')

// 고른 요리로 받은 뱃지 (태그로 미리 골라 둠)
const completionBadgeCodes = computed(() => {
  const completion = completions.value.find((row) => row.completion_id === completionId.value)
  return completion?.badge_codes ?? []
})

// 아직 채우지 않은 필수 항목 (다 채웠으면 빈 글자)
const missingText = computed(() => {
  const missing = []
  if (images.value.length === 0) missing.push('사진')
  if (content.value.trim() === '') missing.push('본문')
  if (missing.length === 0) return ''
  return `더 채워 주세요: ${missing.join(', ')}`
})

const canSubmit = computed(() => missingText.value === '' && !isUploading.value && !saving.value)

const submitLabel = computed(() => {
  if (saving.value) return '저장하는 중...'
  return isEdit.value ? '수정하기' : '올리기'
})

const cancelLink = computed(() => {
  if (isEdit.value) return { name: 'post-detail', params: { id: route.params.id } }
  return { name: 'community' }
})

const completionHelp = computed(() => {
  if (completionState.value === 'loading') return '완료한 요리를 불러오는 중이에요.'
  if (completionState.value === 'failed') {
    return '완료한 요리를 불러오지 못했어요. 연결하지 않고도 글을 올릴 수 있어요.'
  }
  if (completions.value.length === 0) return '최근 7일 안에 완료한 요리가 없어요.'
  return '고르면 레시피와 소진 배지가 글에 함께 표시돼요. 올린 뒤에는 바꿀 수 없어요.'
})

// 사진 오류는 목록 전체(image_paths)나 한 장(image_paths.0)에 붙어서 옴
const imageError = computed(() => {
  for (const [field, messages] of Object.entries(fieldErrors.value)) {
    if (field.startsWith('image_paths')) return messages[0]
  }
  return ''
})

// 작성 화면과 수정 화면이 같은 컴포넌트라, 주소가 바뀌면 처음부터 다시 준비 (처음 열 때 포함)
watch(() => route.fullPath, prepare, { immediate: true })

async function prepare() {
  if (route.name !== 'post-new' && route.name !== 'post-edit') return

  images.value = []
  content.value = ''
  badgeCodes.value = []
  loadError.value = ''
  errorMessage.value = ''
  fieldErrors.value = {}
  completionId.value = null
  const path = route.fullPath
  if (!isEdit.value) {
    loadCompletions(path)
    return
  }

  loading.value = true
  try {
    const post = await fetchPost(route.params.id)
    if (path !== route.fullPath) return
    if (!post.is_mine) {
      loadError.value = '내가 쓴 글만 수정할 수 있어요.'
      return
    }
    images.value = post.images
    content.value = post.content
    badgeCodes.value = post.feed.badge_tags.map((tag) => tag.code)
  } catch (error) {
    if (path === route.fullPath) loadError.value = error.message
  } finally {
    if (path === route.fullPath) loading.value = false
  }
}

// 고를 수 있는 완료 기록을 불러오고, 주소의 completion_id가 그 안에 있으면 미리 고름
async function loadCompletions(path) {
  completions.value = []
  completionState.value = 'loading'
  try {
    const results = await fetchLinkableCompletions()
    if (path !== route.fullPath) return
    completions.value = results
    completionState.value = 'ready'
    for (const completion of results) {
      if (String(completion.completion_id) === route.query.completion_id) {
        completionId.value = completion.completion_id
      }
    }
  } catch {
    if (path === route.fullPath) completionState.value = 'failed'
  }
}

// 예: 두부조림 · 2026-12-22 18:30 · 먼저 쓸 재료 2개 소진
function completionLabel(completion) {
  const label = `${completion.recipe_name}, ${formatDateTime(completion.created_at)}`
  if (completion.use_first_used_cnt === 0) return label
  return `${label}, 먼저 쓸 재료 ${completion.use_first_used_cnt}개 소진`
}

async function submit() {
  if (!canSubmit.value) return

  const imagePaths = []
  for (const image of images.value) {
    imagePaths.push(image.image_path)
  }
  const body = {
    content: content.value,
    image_paths: imagePaths,
    badge_codes: badgeCodes.value,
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
      if (completionId.value) body.completion_id = completionId.value
      post = await createBrag(body)
      const message = '글을 올렸어요.'
      toast.show(message + earnedBadgeText(post.badges_earned), { type: 'success' })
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
.post-form {
  max-width: 640px;
}
</style>
