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

// 조사 붙이기: 마지막 글자에 받침이 있으면 앞의 조사, 없으면 뒤의 조사
// 예: withJosa('간장', '을', '를') -> '간장을', withJosa('두부', '이', '가') -> '두부가'
export function withJosa(word, withBatchim, withoutBatchim) {
  if (!word) return '' // 빈 값이면 조사도 붙이지 않음

  const code = word.charCodeAt(word.length - 1) - 0xac00 // '가'부터 몇 번째 글자인지

  // 한글이 아니면(영어·숫자 등) 받침이 없는 것으로 처리
  if (code < 0 || code > 11171) return `${word}${withoutBatchim}`

  const hasBatchim = code % 28 !== 0
  return `${word}${hasBatchim ? withBatchim : withoutBatchim}`
}

// 오늘 날짜를 'YYYY-MM-DD'로 (브라우저 로컬 시간 기준, toISOString은 UTC라 새벽에 하루 밀림)
export function todayString() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0') // getMonth()는 0부터 시작
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}
