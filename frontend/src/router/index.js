/*
 * 페이지 주소와 화면을 연결하고, 로그인이 필요한 화면을 막는 파일입니다.
 * 새 화면을 추가하려면 routes 배열에 주소와 화면 파일을 추가합니다.
 */

import { createRouter, createWebHistory } from 'vue-router'

import { getRefresh } from '@/api/token'
import BlankLayout from '@/layouts/BlankLayout.vue'
import DefaultLayout from '@/layouts/DefaultLayout.vue'

const routes = [
  // 첫 화면은 레시피 (v2: 홈과 레시피를 합침)
  { path: '/', redirect: { name: 'recipes' } },

  // 상단 메뉴 없는 화면 (로그인 없이 접근 가능)
  {
    path: '/',
    component: BlankLayout,
    children: [
      { path: 'login', name: 'login', component: () => import('@/views/auth/LoginView.vue') },
      { path: 'signup', name: 'signup', component: () => import('@/views/auth/SignupView.vue') },
      {
        // 비밀번호 찾기 (AUTH-07)
        path: 'password-reset',
        name: 'password-reset',
        component: () => import('@/views/auth/PasswordResetView.vue'),
      },
      {
        // 구글·카카오·네이버 로그인 화면에서 돌아오는 곳 (AUTH-06)
        path: 'auth/:provider',
        name: 'social-callback',
        component: () => import('@/views/auth/SocialCallbackView.vue'),
      },
    ],
  },

  // 상단 메뉴 있는 화면 (기본은 로그인 필요)
  {
    path: '/',
    component: DefaultLayout,
    meta: { requiresAuth: true },
    children: [
      {
        path: 'recipes',
        name: 'recipes',
        component: () => import('@/views/recipe/RecipeListView.vue'),
        meta: { requiresAuth: false }, // 비회원도 레시피 목록 열람 가능 (REC-04)
      },
      {
        path: 'recipes/:id',
        name: 'recipe-detail',
        component: () => import('@/views/recipe/RecipeDetailView.vue'),
        meta: { requiresAuth: false }, // 비회원도 열람 가능 (REC-03)
      },
      {
        // 요리 완료 확인 화면 (REC-05, 로그인 필요)
        path: 'recipes/:id/complete',
        name: 'recipe-complete',
        component: () => import('@/views/recipe/RecipeCompleteView.vue'),
      },
      { path: 'fridge', name: 'fridge', component: () => import('@/views/fridge/FridgeView.vue') },
      {
        // 장보기 (REC-08, 내 재료의 두 번째 탭)
        path: 'fridge/shopping',
        name: 'shopping',
        component: () => import('@/views/fridge/ShoppingView.vue'),
      },
      {
        // 캡처 업로드·인식 (INV-01)
        path: 'captures/new',
        name: 'capture-upload',
        component: () => import('@/views/capture/CaptureUploadView.vue'),
      },
      {
        // 캡처 인식 결과 (INV-01, 확인·저장은 INV-02)
        path: 'captures/:id',
        name: 'capture-review',
        component: () => import('@/views/capture/CaptureReviewView.vue'),
      },
      {
        path: 'community',
        name: 'community',
        component: () => import('@/views/community/CommunityView.vue'),
      },
      {
        // 자랑 글 작성 (COM-02, ?completion_id=로 요리 완료 기록 연결)
        path: 'community/new',
        name: 'post-new',
        component: () => import('@/views/community/PostFormView.vue'),
      },
      {
        // 자랑 글 수정 (COM-02)
        path: 'community/posts/:id/edit',
        name: 'post-edit',
        component: () => import('@/views/community/PostFormView.vue'),
      },
      {
        // 레시피 공유 글 작성 (COM-03)
        path: 'community/new/recipe',
        name: 'recipe-post-new',
        component: () => import('@/views/community/RecipePostFormView.vue'),
      },
      {
        // 레시피 공유 글 수정 (COM-03)
        path: 'community/posts/:id/edit-recipe',
        name: 'recipe-post-edit',
        component: () => import('@/views/community/RecipePostFormView.vue'),
      },
      {
        // 나눔 목록 (COM-05)
        path: 'community/share',
        name: 'share',
        component: () => import('@/views/community/ShareListView.vue'),
      },
      {
        // 나눔 글 작성 (COM-06, ?group_id=로 내 재료에서 고른 재료 연결)
        path: 'community/new/share',
        name: 'share-new',
        component: () => import('@/views/community/ShareFormView.vue'),
      },
      {
        // 나눔 글 수정 (COM-06)
        path: 'community/posts/:id/edit-share',
        name: 'share-edit',
        component: () => import('@/views/community/ShareFormView.vue'),
      },
      {
        // 내 채팅 목록 (COM-10)
        path: 'community/chats',
        name: 'chats',
        component: () => import('@/views/chat/ChatListView.vue'),
      },
      {
        // 나눔 글 1:1 채팅 (COM-10)
        path: 'community/chats/:id(\\d+)',
        name: 'chat-room',
        component: () => import('@/views/chat/ChatRoomView.vue'),
      },
      {
        // 게시글 상세 (COM-04)
        path: 'community/posts/:id',
        name: 'post-detail',
        component: () => import('@/views/community/PostDetailView.vue'),
      },
      {
        path: 'ranking',
        name: 'ranking',
        component: () => import('@/views/ranking/RankingView.vue'),
      },
      {
        path: 'notifications',
        name: 'notifications',
        component: () => import('@/views/notification/NotificationView.vue'),
      },
      {
        // 사용자 프로필 (AUTH-05)
        path: 'users/:id(\\d+)',
        name: 'user-profile',
        component: () => import('@/views/profile/ProfileView.vue'),
      },
      { path: 'mypage', name: 'mypage', component: () => import('@/views/mypage/MyPageView.vue') },
      {
        // 프로필 수정 (AUTH-03)
        path: 'mypage/edit',
        name: 'profile-edit',
        component: () => import('@/views/mypage/ProfileEditView.vue'),
      },
      {
        // 점수 내역 (SCR-02)
        path: 'mypage/scores',
        name: 'score-history',
        component: () => import('@/views/mypage/ScoreHistoryView.vue'),
      },
      {
        // 없는 주소 (상단 메뉴로 다른 화면에 갈 수 있게 이 틀 안에 둠, 비회원도 볼 수 있음)
        path: ':pathMatch(.*)*',
        name: 'not-found',
        component: () => import('@/views/common/NotFoundView.vue'),
        meta: { requiresAuth: false },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior: () => ({ top: 0 }), // 페이지 이동 시 맨 위로
})

// 로그인이 필요한 화면인데 refresh가 없으면 로그인 화면으로 (가려던 주소는 redirect에 저장)
// access는 새로고침하면 사라지므로 refresh로 로그인 여부를 판단 (access는 첫 API 요청에서 재발급)
router.beforeEach((to) => {
  // 자식 화면의 설정이 부모보다 우선 (예: 레시피 상세는 비회원 허용)
  const requiresAuth = to.matched.reduce(
    (result, record) => record.meta.requiresAuth ?? result,
    false,
  )

  if (requiresAuth && !getRefresh()) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
})

export default router
