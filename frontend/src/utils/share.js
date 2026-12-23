/*
 * 나눔 글의 거래 상태·거래 방식을 화면 글자로 바꾸는 값입니다. (COM-05·06)
 */

// 거래 상태 (value: API의 trade_status, badge: Bootstrap 배지 클래스)
export const TRADE_STATUSES = [
  { value: 'open', label: '나눔중', badge: 'text-bg-success' },
  { value: 'reserved', label: '예약중', badge: 'text-bg-warning' },
  { value: 'done', label: '완료', badge: 'text-bg-secondary' },
]

// 거래 방식 (value: API의 share_type)
export const SHARE_TYPES = [
  { value: 'give', label: '나눔' },
  { value: 'exchange', label: '교환' },
]

// 값에 맞는 항목 찾기: findOption(TRADE_STATUSES, 'open').label -> '나눔중'
export function findOption(options, value) {
  return options.find((option) => option.value === value)
}
