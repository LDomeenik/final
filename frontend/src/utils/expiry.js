/*
 * 소비기한 배지 규칙입니다.
 * 냉장고 그림·먼저 챙길 재료·상세 패널에서 같은 배지를 쓰도록 이 함수 하나로 계산합니다.
 */

// expiry: { days_left, status, ... } -> { text, type }
// type: 'ok'(여유) | 'expiring'(임박) | 'expired'(지남, 확인 포함) -> 화면에서 색 클래스로 사용
export function getExpiryBadge(expiry) {
  const { status, days_left: daysLeft } = expiry

  if (status === 'check_needed') {
    return { text: '확인', type: 'expired' }
  }
  if (status === 'expired') {
    return { text: '지남', type: 'expired' }
  }
  if (status === 'expiring') {
    return { text: daysLeft === 0 ? 'D-day' : `D-${daysLeft}`, type: 'expiring' }
  }
  return { text: `${daysLeft}일`, type: 'ok' }
}
