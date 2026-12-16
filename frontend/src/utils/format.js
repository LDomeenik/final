/*
 * 화면에 보여 줄 날짜·시각·금액 형식을 맞추는 공통 함수입니다.
 * 형식 규칙은 API 명세 0.5 (시각 2026-11-27 11:34, 날짜 2026-11-27, 금액 원 단위 정수)를 따릅니다.
 */

// 날짜: '2026-12-10' 또는 '2026-12-10T15:34:05+09:00' -> '2026-12-10'
export function formatDate(value) {
  if (!value) return ''
  return value.slice(0, 10)
}

// 시각: '2026-12-10T15:34:05.717485+09:00' -> '2026-12-10 15:34'
// 서버가 항상 한국 시간(+09:00)으로 보내므로 글자를 잘라서 씀 (브라우저 시간대의 영향을 받지 않음)
export function formatDateTime(value) {
  if (!value) return ''
  return `${value.slice(0, 10)} ${value.slice(11, 16)}`
}

// 금액: 1800 -> '1,800원', 가격 미입력(null) -> ''
export function formatPrice(value) {
  if (value === null || value === undefined) return ''
  return `${value.toLocaleString('ko-KR')}원`
}
