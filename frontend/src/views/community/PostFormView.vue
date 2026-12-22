<!--
  자랑 글 작성·수정 화면입니다. (COM-02, 로그인 필요)
  - 작성: /community/new (요리 완료 화면에서 오면 ?completion_id=3 으로 완료 기록을 연결)
  - 수정: /community/posts/3/edit (본문·사진만 바꿀 수 있고, 완료 기록 연결은 그대로)
  TODO(REC-05): 요리 완료 화면의 "피드에 자랑하기" 버튼이 completion_id를 넘기도록 연결
-->
<template>
  <section class="post-form mx-auto">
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
      <div class="card-body d-grid gap-4 p-4">
        <!-- 연결할 요리 완료 기록 (작성할 때만) -->
        <div
          v-if="completionId"
          class="completion-note d-flex align-items-center justify-content-between rounded-3 p-3"
        >
          <span class="small fw-bold">방금 완료한 요리와 레시피가 글에 함께 표시돼요</span>
          <BaseButton variant="outline" size="sm" @click="completionId = null">
            연결 빼기
          </BaseButton>
        </div>
        <p v-if="fieldErrors.completion_id" class="small text-danger mb-0" role="alert">
          {{ fieldErrors.completion_id[0] }}
        </p>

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

        <p v-if="errorMessage" class="alert alert-danger mb-0" role="alert">{{ errorMessage }}</p>

        <div class="d-flex justify-content-end gap-2">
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

import { createBrag, fetchPost, updatePost } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import ImagePicker from '@/components/community/ImagePicker.vue'
import { useToastStore } from '@/stores/toast'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

// 서버와 같은 기준 (서버도 한 번 더 확인)
const CONTENT_MAX_LENGTH = 2000

const images = ref([]) // [{ image_path, url }]
const content = ref('')
const completionId = ref(null)

const loading = ref(false)
const loadError = ref('')
const isUploading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const fieldErrors = ref({}) // 서버가 보낸 입력값 오류 { content: ['...'] }

const isEdit = computed(() => route.name === 'post-edit')

const canSubmit = computed(
  () =>
    images.value.length > 0 && content.value.trim() !== '' && !isUploading.value && !saving.value,
)

const submitLabel = computed(() => {
  if (saving.value) return '저장하는 중...'
  return isEdit.value ? '수정하기' : '올리기'
})

const cancelLink = computed(() => {
  if (isEdit.value) return { name: 'post-detail', params: { id: route.params.id } }
  return { name: 'community' }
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
  loadError.value = ''
  errorMessage.value = ''
  fieldErrors.value = {}
  completionId.value = isEdit.value ? null : readCompletionId()
  if (!isEdit.value) return

  const path = route.fullPath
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
  } catch (error) {
    if (path === route.fullPath) loadError.value = error.message
  } finally {
    if (path === route.fullPath) loading.value = false
  }
}

// 주소의 completion_id (숫자가 아니면 연결하지 않음)
function readCompletionId() {
  const id = Number(route.query.completion_id)
  return Number.isInteger(id) && id > 0 ? id : null
}

async function submit() {
  if (!canSubmit.value) return

  const imagePaths = []
  for (const image of images.value) {
    imagePaths.push(image.image_path)
  }
  const body = { content: content.value, image_paths: imagePaths }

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
.post-form {
  max-width: 640px;
}

.completion-note {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
}
</style>
