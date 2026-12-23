<!--
  장보기 메모 한 줄입니다. (REC-08)
  체크하면 샀음으로 바뀝니다. 살 것에는 쇼핑몰 검색 링크를 보여 줍니다.
-->
<template>
  <li class="list-group-item d-flex flex-wrap align-items-center gap-2 py-2">
    <div class="form-check d-flex align-items-center gap-2 flex-grow-1 mb-0">
      <input
        :id="`memo-${memo.memo_id}`"
        class="form-check-input mt-0"
        type="checkbox"
        :checked="memo.is_done"
        :disabled="disabled"
        @click.prevent="emit('toggle')"
      />
      <label
        :for="`memo-${memo.memo_id}`"
        :class="[
          'form-check-label text-break py-1',
          memo.is_done ? 'text-decoration-line-through text-body-secondary' : 'fw-bold',
        ]"
      >
        {{ memo.name }}
      </label>
    </div>

    <template v-if="!memo.is_done">
      <a
        v-for="link in getShopSearchLinks(memo.name)"
        :key="link.name"
        :href="link.url"
        target="_blank"
        rel="noopener noreferrer"
        class="shop-link btn btn-white btn-sm"
        :aria-label="`${link.name}에서 ${memo.name} 검색 (새 창)`"
      >
        {{ link.name }}<span class="link-text">에서 검색</span> <span aria-hidden="true">↗</span>
      </a>
    </template>

    <button
      type="button"
      class="btn btn-sm btn-link text-body-secondary"
      :disabled="disabled"
      :aria-label="`${memo.name} 삭제`"
      @click="emit('remove')"
    >
      삭제
    </button>
  </li>
</template>

<script setup>
import { getShopSearchLinks } from '@/utils/shops'

defineProps({
  memo: { type: Object, required: true }, // { memo_id, name, is_done }
  disabled: { type: Boolean, default: false }, // 저장하는 중
})

// toggle: 샀음 표시·해제, remove: 삭제
// 체크 표시는 서버가 저장한 뒤 목록이 바뀌면서 같이 바뀜 (@click.prevent)
const emit = defineEmits(['toggle', 'remove'])
</script>

<style scoped>
/* 휴대폰 너비: 이름과 삭제가 한 줄, 쇼핑몰 버튼은 그 아래 한 줄 */
@media (max-width: 767.98px) {
  .form-check {
    flex-basis: 70%;
  }

  .shop-link {
    order: 1;
  }

  .link-text {
    display: none;
  }
}
</style>
