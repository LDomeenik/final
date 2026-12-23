<!--
  게시글 사진 고르기입니다. (COM-02·03, 기본 5장까지)
  사진을 고르면 바로 업로드하고, 받은 경로를 v-model로 돌려줍니다. 첫 번째 사진이 대표 사진입니다.

  사용 예: <ImagePicker v-model="images" @busy="isUploading = $event" />
-->
<template>
  <div>
    <ul class="picker list-unstyled d-flex flex-wrap gap-2 mb-2">
      <li v-for="(image, index) in images" :key="image.image_path" class="position-relative">
        <img :src="image.url" :alt="`올린 사진 ${index + 1}`" class="tile" />
        <span v-if="showMain && index === 0" class="main-label badge text-bg-primary">대표</span>
        <button
          type="button"
          class="remove-button"
          :aria-label="`사진 ${index + 1} 빼기`"
          :disabled="uploading"
          @click="remove(image)"
        >
          ×
        </button>
      </li>

      <!-- 사진 추가 (다 채우면 숨김) -->
      <li v-if="images.length < max">
        <button
          type="button"
          class="tile add-tile text-body-secondary small"
          :disabled="uploading"
          @click="fileInput.click()"
        >
          {{ uploading ? '올리는 중...' : addLabel }}
        </button>
      </li>
    </ul>
    <input
      ref="fileInput"
      type="file"
      accept="image/jpeg,image/png,image/webp"
      :multiple="max > 1"
      class="d-none"
      aria-label="사진 파일"
      @change="onPick"
    />

    <p class="small text-body-secondary mb-0">
      {{ images.length }}/{{ max }}장, jpg, png, webp, 한 장에 {{ maxMb }}MB 이하
    </p>
    <p v-if="errorMessage" class="small text-danger mb-0" role="alert">{{ errorMessage }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'

import { uploadImage } from '@/api/uploads'

// 서버와 같은 기준 (서버도 한 번 더 확인)
const TYPES = ['image/jpeg', 'image/png', 'image/webp']

const props = defineProps({
  // 최대 장수
  max: { type: Number, default: 5 },
  // 업로드 용도 (post | recipe_step | profile | chat)
  purpose: { type: String, default: 'post' },
  // 첫 번째 사진에 "대표" 표시
  showMain: { type: Boolean, default: true },
  addLabel: { type: String, default: '+ 사진 추가' },
})

const maxMb = props.purpose === 'profile' ? 5 : 10

// [{ image_path, url }]
const images = defineModel({ type: Array, required: true })

// 업로드를 시작하면 true, 끝나면 false (글 올리기 버튼을 잠그는 데 사용)
const emit = defineEmits(['busy'])

const fileInput = ref(null)
const uploading = ref(false)
const errorMessage = ref('')

async function onPick(event) {
  const files = Array.from(event.target.files)
  event.target.value = '' // 같은 파일을 다시 골라도 change가 일어나게
  if (files.length === 0) return

  errorMessage.value = ''
  uploading.value = true
  emit('busy', true)
  // v-model 값은 부모가 다시 그려진 뒤에 바뀌므로, 올리는 동안의 목록은 따로 둠
  const current = [...images.value]
  // 고른 순서대로 붙도록 한 장씩 올림
  for (const file of files) {
    if (current.length >= props.max) {
      errorMessage.value = `사진은 ${props.max}장까지 올릴 수 있어요.`
      break
    }
    const problem = checkFile(file)
    if (problem) {
      errorMessage.value = problem
      continue
    }
    try {
      current.push(await uploadImage(file, props.purpose))
      images.value = [...current]
    } catch (error) {
      errorMessage.value = error.message
    }
  }
  uploading.value = false
  emit('busy', false)
}

// 보내기 전에 형식·용량 확인 (문제가 없으면 빈 글자)
function checkFile(file) {
  if (!TYPES.includes(file.type)) return 'jpg, png, webp 이미지만 올릴 수 있어요.'
  if (file.size > maxMb * 1024 * 1024) return `${maxMb}MB 이하의 이미지만 올릴 수 있어요.`
  return ''
}

function remove(target) {
  const remaining = []
  for (const image of images.value) {
    if (image !== target) remaining.push(image)
  }
  images.value = remaining
  errorMessage.value = ''
}
</script>

<style scoped>
.tile {
  display: block;
  width: 112px;
  height: 112px;
  border-radius: var(--bs-border-radius);
  object-fit: cover;
  background: var(--color-surface-muted);
}

.add-tile {
  border: 2px dashed var(--bs-border-color);
  background: var(--color-surface);
}

.main-label {
  position: absolute;
  bottom: 6px;
  left: 6px;
}

.remove-button {
  position: absolute;
  top: 4px;
  right: 4px;
  width: 28px;
  height: 28px;
  border: 0;
  border-radius: 50%;
  background: rgb(0 0 0 / 60%);
  color: #fff;
  line-height: 1;
}
</style>
