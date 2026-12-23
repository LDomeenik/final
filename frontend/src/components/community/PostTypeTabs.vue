<!--
  글쓰기 화면 위쪽에서 글 종류를 고르는 탭입니다. (COM-02·03·06, 작성할 때만 보여 줌)
-->
<template>
  <ul class="nav nav-underline mb-3" aria-label="글 종류">
    <li v-for="type in TYPES" :key="type.name" class="nav-item">
      <RouterLink
        :to="{ name: type.name }"
        :class="['nav-link', { active: route.name === type.name }]"
      >
        {{ type.label }}
      </RouterLink>
    </li>
  </ul>
</template>

<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()

const TYPES = [
  { label: '요리 자랑', name: 'post-new' },
  { label: '레시피 공유', name: 'recipe-post-new' },
  { label: '나눔·교환', name: 'share-new' },
]
</script>
