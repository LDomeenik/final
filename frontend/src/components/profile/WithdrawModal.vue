<!--
  회원 탈퇴 확인 창입니다. (AUTH-04)
  되돌릴 수 없어서 무엇이 지워지는지 알려 주고, 비밀번호를 다시 입력해야 탈퇴됩니다.
  소셜로 가입한 계정은 비밀번호가 없어서 확인란을 체크합니다.
  열 때마다 새로 만들어 입력한 비밀번호가 남지 않게, 쓰는 화면에서 v-if로 열고 닫습니다.
-->
<template>
  <BaseModal open title="정말 탈퇴할까요?" :closable="!saving" @close="emit('close')">
    <form id="withdraw-form" @submit.prevent="submit">
      <p class="fw-bold mb-2">탈퇴하면 되돌릴 수 없어요.</p>
      <ul class="small text-body-secondary ps-3">
        <li>이메일, 닉네임, 프로필 사진과 소개가 지워져요.</li>
        <li>나눔중·예약중인 나눔 글은 삭제돼요.</li>
        <li>그 밖의 글과 댓글은 "탈퇴한 사용자"가 쓴 것으로 남아요.</li>
      </ul>

      <div v-if="!hasPassword" class="form-check">
        <input
          id="withdraw-confirm"
          type="checkbox"
          required
          class="form-check-input"
          aria-describedby="withdraw-error"
        />
        <label for="withdraw-confirm" class="form-check-label"
          >되돌릴 수 없는 것을 확인했어요</label
        >
      </div>
      <label v-if="hasPassword" for="withdraw-password" class="form-label">비밀번호</label>
      <input
        v-if="hasPassword"
        id="withdraw-password"
        v-model="password"
        type="password"
        autocomplete="current-password"
        required
        class="form-control"
        aria-describedby="withdraw-error"
        @input="errorMessage = ''"
      />
      <div id="withdraw-error" class="form-text text-danger" role="alert">{{ errorMessage }}</div>
    </form>

    <template #footer>
      <BaseButton variant="outline" :disabled="saving" @click="emit('close')">취소</BaseButton>
      <!-- 버튼이 form 바깥(아래 버튼 영역)에 있어서 form 속성으로 연결 -->
      <BaseButton type="submit" form="withdraw-form" variant="danger" :disabled="saving">
        {{ saving ? '탈퇴하는 중...' : '탈퇴하기' }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { withdraw } from '@/api/auth'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'

const emit = defineEmits(['close'])

const router = useRouter()
const toast = useToastStore()

// 창이 열린 동안의 값으로 고정 (탈퇴하면 사용자 정보가 비워짐)
const hasPassword = useAuthStore().user.has_password

const password = ref('')
const errorMessage = ref('')
const saving = ref(false)

async function submit() {
  errorMessage.value = ''
  saving.value = true
  try {
    await withdraw(password.value)
    toast.show('탈퇴했어요. 그동안 이용해 주셔서 고마워요', { type: 'success' })
    router.push({ name: 'recipes' })
  } catch (error) {
    // 비밀번호 칸의 오류면 그 문구를, 아니면(연결 오류 등) 전체 문구를 보여줌
    errorMessage.value = error.fields?.password?.join(' ') ?? error.message
  } finally {
    saving.value = false
  }
}
</script>
