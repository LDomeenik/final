<!--
  글에 붙은 뱃지를 해시태그처럼 보여 줍니다. (SCR-03, 예: #한번에재료3개소진 #요리10회)
  붙은 뱃지가 없으면 그리지 않습니다.
-->
<template>
  <p v-if="tags.length > 0" class="tags">
    <span v-for="tag in tags" :key="tag.code">{{ badgeTag(tag.name) }}</span>
  </p>
</template>

<script setup>
import { badgeTag } from '@/utils/badge'

defineProps({
  // API의 badge_tags [{ code, name }]
  tags: { type: Array, required: true },
})
</script>

<style scoped>
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0 8px;
  margin: 0;
  color: var(--color-primary);
  font-weight: 600;
}
</style>
