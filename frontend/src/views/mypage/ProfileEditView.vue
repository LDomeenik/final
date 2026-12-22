<!--
  프로필 수정 화면입니다. (AUTH-03, 마이페이지의 "프로필 수정")
  사진·닉네임·소개·활동 지역·가구 인원·선호 요리를 바꾸고, 저장하면 마이페이지로 돌아갑니다.
-->
<template>
  <section class="profile-edit mx-auto">
    <h1 class="h4 fw-bolder mb-3">프로필 수정</h1>

    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      불러오는 중이에요.
    </p>
    <template v-else-if="loadError">
      <p class="alert alert-warning" role="alert">{{ loadError }}</p>
      <BaseButton variant="outline" :to="{ name: 'mypage' }">마이페이지로</BaseButton>
    </template>

    <form v-else class="card" @submit.prevent="submit">
      <div class="card-body d-grid gap-4 p-4">
        <div>
          <p class="form-label">프로필 사진 (선택)</p>
          <ImagePicker
            v-model="images"
            :max="1"
            purpose="profile"
            :show-main="false"
            @busy="isUploading = $event"
          />
          <p v-if="fieldErrors.profile_image_path" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.profile_image_path[0] }}
          </p>
        </div>

        <div>
          <label for="profile-nickname" class="form-label">닉네임 (2~20자)</label>
          <input
            id="profile-nickname"
            v-model="nickname"
            class="form-control"
            autocomplete="nickname"
            minlength="2"
            maxlength="20"
            required
          />
          <p v-if="fieldErrors.nickname" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.nickname[0] }}
          </p>
        </div>

        <div>
          <label for="profile-bio" class="form-label">한 줄 소개 (선택)</label>
          <input
            id="profile-bio"
            v-model="bio"
            class="form-control"
            maxlength="100"
            placeholder="예: 두부 요리를 좋아해요"
          />
          <p v-if="fieldErrors.bio" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.bio[0] }}
          </p>
        </div>

        <fieldset>
          <legend class="form-label">활동 지역 (선택)</legend>
          <RegionSelect v-model="regionCode" empty-label="선택 안 함" />
          <p class="small text-body-secondary mt-1 mb-0">지역 랭킹에 사용돼요.</p>
          <p v-if="fieldErrors.region_code" class="small text-danger mb-0" role="alert">
            {{ fieldErrors.region_code[0] }}
          </p>
        </fieldset>

        <div>
          <label for="profile-household" class="form-label">가구 인원 (선택)</label>
          <select id="profile-household" v-model="householdSize" class="form-select">
            <option :value="null">선택 안 함</option>
            <option v-for="count in 10" :key="count" :value="count">{{ count }}명</option>
          </select>
        </div>

        <fieldset>
          <legend class="form-label">선호 요리 (선택, 여러 개 가능)</legend>
          <div class="d-flex flex-wrap gap-2">
            <template v-for="cuisine in CUISINES" :key="cuisine">
              <input
                :id="`cuisine-${cuisine}`"
                v-model="preferredCuisines"
                type="checkbox"
                class="btn-check"
                :value="cuisine"
                autocomplete="off"
              />
              <label
                :for="`cuisine-${cuisine}`"
                class="btn btn-sm btn-outline-primary rounded-pill"
              >
                {{ cuisine }}
              </label>
            </template>
          </div>
        </fieldset>

        <p v-if="errorMessage" class="alert alert-danger mb-0" role="alert">{{ errorMessage }}</p>

        <div class="d-flex justify-content-end gap-2">
          <BaseButton variant="outline" :to="{ name: 'mypage' }" :disabled="saving"
            >취소</BaseButton
          >
          <BaseButton type="submit" :disabled="isUploading || saving">
            {{ saving ? '저장하는 중...' : '저장하기' }}
          </BaseButton>
        </div>
      </div>
    </form>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { loadMe } from '@/api/auth'
import { updateProfile } from '@/api/users'
import BaseButton from '@/components/common/BaseButton.vue'
import RegionSelect from '@/components/common/RegionSelect.vue'
import ImagePicker from '@/components/community/ImagePicker.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import { CUISINES } from '@/utils/cuisines'

const router = useRouter()
const auth = useAuthStore()
const toast = useToastStore()

const images = ref([]) // [{ image_path, url }] 최대 1장 (지금 쓰는 사진은 image_path가 null)
const nickname = ref('')
const bio = ref('')
const regionCode = ref('')
const householdSize = ref(null)
const preferredCuisines = ref([])

const loading = ref(true)
const loadError = ref('')
const isUploading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const fieldErrors = ref({}) // 서버가 보낸 입력값 오류 { nickname: ['...'] }

load()

// 지금 내 정보로 입력칸을 채움 (로그인 직후의 사용자 정보에는 소개 등이 없어서 다시 받음)
async function load() {
  try {
    await loadMe()
    const user = auth.user
    if (user.profile_image_url) {
      images.value = [{ image_path: null, url: user.profile_image_url }]
    }
    nickname.value = user.nickname
    bio.value = user.bio ?? ''
    regionCode.value = user.region?.region_code ?? ''
    householdSize.value = user.household_size
    preferredCuisines.value = [...user.preferred_cuisines]
  } catch (error) {
    loadError.value = error.message
  } finally {
    loading.value = false
  }
}

async function submit() {
  const body = {
    nickname: nickname.value,
    bio: bio.value,
    region_code: regionCode.value || null,
    household_size: householdSize.value,
    preferred_cuisines: preferredCuisines.value,
  }
  // 사진은 바꿨을 때만 보냄 (뺐으면 빈 글자)
  if (images.value.length === 0) {
    body.profile_image_path = ''
  } else if (images.value[0].image_path) {
    body.profile_image_path = images.value[0].image_path
  }

  saving.value = true
  errorMessage.value = ''
  fieldErrors.value = {}
  try {
    await updateProfile(body)
    toast.show('프로필을 저장했어요', { type: 'success' })
    router.push({ name: 'mypage' })
  } catch (error) {
    fieldErrors.value = error.fields ?? {}
    errorMessage.value = error.message
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.profile-edit {
  max-width: 640px;
}
</style>
