<!--
  냉장고 그림의 칸 하나입니다. (냉동, 냉장 선반, 채소칸, 도어, 실온 선반)
  칸 이름과 그 칸의 재료 묶음을 받아 보여 줍니다.
-->
<template>
  <div class="fridge-zone">
    <h2>{{ label }}</h2>

    <!-- 재료가 없는 칸 -->
    <p v-if="groups.length === 0">비어 있어요</p>

    <!-- 재료가 있는 칸: 같은 재료는 한 줄로 묶음 -->
    <ul v-else>
      <li v-for="group in groups" :key="group.ingredient.ingredient_id">
        <IngredientIcon :name="group.ingredient.ingredient_name" size="sm" />
        {{ group.ingredient.ingredient_name }} ·
        {{ group.items.length > 1 ? `${group.items.length}건` : group.items[0].quantity.text }}
        ·
        {{ getExpiryBadge(group.items[0].expiry).text }}
      </li>
    </ul>
  </div>
</template>

<script setup>
import IngredientIcon from '@/components/common/IngredientIcon.vue'
import { getExpiryBadge } from '@/utils/expiry'

defineProps({
  // 칸 이름 (예: 냉장 선반)
  label: {
    type: String,
    required: true,
  },
  // 이 칸의 재료 묶음 [{ ingredient, items: [...] }, ...] (items[0]이 가장 빠른 건)
  groups: {
    type: Array,
    required: true,
  },
})
</script>
