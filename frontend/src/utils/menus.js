/*
 * 주요 메뉴 목록입니다. 상단 메뉴(AppHeader)와 휴대폰 하단 탭(BottomTabs)이 함께 씁니다.
 * 주소는 router/index.js와 맞춰야 합니다.
 */

export const MENUS = [
  { label: '레시피', to: '/recipes' },
  { label: '내 재료', to: '/fridge' },
  { label: '커뮤니티', to: '/community' },
  { label: '랭킹', to: '/ranking' },
]

// 지금 주소가 이 메뉴 아래인지 (예: /recipes/3 이면 '레시피' 메뉴 선택)
// router-link-active는 부모·자식 라우트만 보므로, 형제 라우트인 상세 화면을 위해 주소로 직접 판단
export function isMenuActive(path, to) {
  return path === to || path.startsWith(`${to}/`)
}
