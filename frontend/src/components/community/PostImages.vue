<!--
  게시글 사진 슬라이드입니다. (COM-04)
  한 장씩 보여 주고, 두 장 이상이면 이전·다음 버튼과 "1 / 3" 표시가 나옵니다.
-->
<template>
  <div
    class="position-relative"
    role="group"
    aria-roledescription="슬라이드"
    aria-label="게시글 사진"
  >
    <img :src="images[index].url" :alt="`${alt} ${index + 1}번째`" class="post-image" />

    <template v-if="images.length > 1">
      <button
        type="button"
        class="slide-button prev"
        aria-label="이전 사진"
        :disabled="index === 0"
        @click="index -= 1"
      >
        ‹
      </button>
      <button
        type="button"
        class="slide-button next"
        aria-label="다음 사진"
        :disabled="index === images.length - 1"
        @click="index += 1"
      >
        ›
      </button>
      <span class="slide-count badge rounded-pill" aria-live="polite">
        {{ index + 1 }} / {{ images.length }}
      </span>
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  // [{ image_path, url }] (1장 이상)
  images: { type: Array, required: true },
  // 사진 설명 앞부분 (예: "미나님이 올린 요리 사진")
  alt: { type: String, required: true },
})

const index = ref(0) // 지금 보여 주는 사진
</script>

<style scoped>
/* 상세에서는 사진을 자르지 않고 전부 보여 줌 */
.post-image {
  display: block;
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: contain;
  background: var(--color-surface-muted);
}

.slide-button {
  position: absolute;
  top: 50%;
  width: 44px;
  height: 44px;
  border: 0;
  border-radius: 50%;
  background: rgb(255 255 255 / 85%);
  color: var(--color-text);
  font-size: 24px;
  line-height: 1;
  transform: translateY(-50%);
}

.slide-button:disabled {
  opacity: 0.35;
  cursor: default;
}

.prev {
  left: 12px;
}

.next {
  right: 12px;
}

.slide-count {
  position: absolute;
  right: 12px;
  bottom: 12px;
  background: rgb(0 0 0 / 60%);
}
</style>
