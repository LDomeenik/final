/*
 * 뱃지를 받았을 때의 문구와 글에 붙는 태그 글자를 만드는 파일입니다. (SCR-03)
 */

// 프로필에 붙일 수 있는 뱃지 수, 글에 태그로 붙일 수 있는 뱃지 수 (서버와 같은 개수)
export const MAX_EQUIPPED = 3
export const MAX_TAGS = 5

// 글에 붙는 태그 글자 (예: '한 번에 재료 3개 소진' → '#한번에재료3개소진')
export function badgeTag(name) {
  return `#${name.replace(/\s/g, '')}`
}

// 토스트 뒤에 붙일 문구 (받은 뱃지가 없으면 빈 글자)
// badges: API의 badges_earned [{ code, name, icon, category, bonus_points }]
// 예: " '첫 캡처 등록' 뱃지를 받았어요!", 점수가 있는 뱃지면 뒤에 " +3점"
export function earnedBadgeText(badges) {
  if (badges.length === 0) return ''
  const names = badges.map((badge) => `'${badge.name}'`).join(', ')
  const points = badges.reduce((sum, badge) => sum + badge.bonus_points, 0)
  return ` ${names} 뱃지를 받았어요!${points > 0 ? ` +${points}점` : ''}`
}
