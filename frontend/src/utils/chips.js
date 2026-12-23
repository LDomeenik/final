/*
 * 내 재료 칩 화면에서 쓰는 묶기·정렬 함수입니다.
 * 서버는 재고를 구매 건 단위로 평평하게 주고, 칩(재료 그룹)·분류 묶음은 여기서 만듭니다. (API 명세 INV-04)
 */

// 칩 묶음 제목 순서 (재료 그룹 분류 7개)
export const CATEGORY_ORDER = [
  '채소·과일',
  '육류',
  '수산물',
  '유제품·계란',
  '가공식품',
  '곡류·가루',
  '소스·양념',
]

// 양념 분류 (ingredients 컬럼 정리 전 이름도 함께, 이름이 바뀌면 옛 이름은 지움)
const SEASONING_CATEGORIES = ['소스·양념', '음료·소스·양념']

export function isSeasoning(category) {
  return SEASONING_CATEGORIES.includes(category)
}

// 분류 순서 번호 (옛 양념 이름은 양념 자리, 목록에 없는 분류는 맨 뒤)
function categoryRank(category) {
  if (isSeasoning(category)) return CATEGORY_ORDER.indexOf('소스·양념')
  const index = CATEGORY_ORDER.indexOf(category)
  return index === -1 ? CATEGORY_ORDER.length : index
}

// 넣은 지 N일째 (오늘 넣으면 1일째): '2026-12-16', '2026-12-21' -> 6
export function daysSince(dateString, todayString) {
  const ONE_DAY = 24 * 60 * 60 * 1000
  // 'YYYY-MM-DD'를 UTC 자정으로 읽어 빼면 서머타임·시간대와 상관없이 날짜 차이만 남음
  const diff = (Date.parse(todayString) - Date.parse(dateString)) / ONE_DAY
  return Math.round(diff) + 1
}

// 구매 건 목록 -> 칩 목록 (같은 group_id는 칩 하나)
// 서버가 넣은 날짜 오래된 순으로 주므로, 그룹의 첫 건이 가장 오래된 건
export function buildChips(items, todayString) {
  const chipsByGroup = new Map() // 순서를 지키면서 group_id로 찾기

  for (const item of items) {
    const { group_id: groupId } = item.ingredient
    const chip = chipsByGroup.get(groupId)

    if (chip) {
      // 얼린 건만 있던 칩에 처음 나온 얼리지 않은 건 → 이 건을 먼저 씀 (건수를 올리기 전에 비교)
      // 화면의 "N일째"도 이 건 기준 (얼린 건의 날짜가 냉장실에 보이지 않게)
      if (!item.is_frozen && chip.frozenCount === chip.count) {
        chip.nextUseDate = item.purchase_date
        chip.days = daysSince(item.purchase_date, todayString)
      }
      chip.count += 1
      if (item.is_frozen) chip.frozenCount += 1
      continue
    }

    chipsByGroup.set(groupId, {
      groupId,
      name: item.ingredient.group_name,
      category: item.ingredient.category,
      icon: item.ingredient.icon,
      oldestDate: item.purchase_date,
      nextUseDate: item.purchase_date, // 다음에 다 씀 처리될 건의 날짜 (얼리지 않은 건 먼저)
      days: daysSince(item.purchase_date, todayString),
      count: 1,
      frozenCount: item.is_frozen ? 1 : 0, // 얼린 건수 (count와 같으면 전부 얼림)
      isUseFirst: item.is_use_first,
      isSeasoning: isSeasoning(item.ingredient.category),
      isEmpty: false,
    })
  }

  return [...chipsByGroup.values()]
}

// 재료 이름 아래의 짧은 설명: "6일째", "6일째, 2건", "6일째, 2건, 냉동 1건"
// 양념은 날짜가 의미 없어 여러 건일 때만 "2건"
export function chipNote(chip) {
  const { days, count, frozenCount } = chip
  const notes = []
  if (!chip.isSeasoning) notes.push(`${days}일째`)
  if (count > 1) notes.push(`${count}건`)
  if (!chip.isSeasoning && frozenCount > 0) {
    notes.push(frozenCount === count ? '냉동' : `냉동 ${frozenCount}건`)
  }
  return notes.join(', ')
}

// 모든 건을 얼린 재료인지 (냉장고 그림에서 냉동실에 넣음)
export function isAllFrozen(chip) {
  return !chip.isSeasoning && chip.frozenCount === chip.count
}

// 반찬통 뚜껑 색 (값은 variables.css의 --lid-*)
const LID_COLORS = {
  '채소·과일': 'var(--lid-vegetable)',
  육류: 'var(--lid-meat)',
  수산물: 'var(--lid-seafood)',
  '유제품·계란': 'var(--lid-dairy)',
  가공식품: 'var(--lid-processed)',
  '곡류·가루': 'var(--lid-grain)',
}

export function lidColor(category, isFrozen) {
  if (isFrozen) return 'var(--lid-frozen)'
  return LID_COLORS[category] ?? 'var(--lid-etc)'
}

// 빈 칩 (최근 14일 안에 다 쓴 그룹, 서버가 최신순으로 줌)
export function buildEmptyChips(recentlyUsed) {
  return recentlyUsed.map((group) => ({
    groupId: group.group_id,
    name: group.group_name,
    category: group.category,
    icon: group.icon,
    isSeasoning: isSeasoning(group.category),
    isEmpty: true,
  }))
}

// 묶음 안 정렬: 양념은 가나다순, 그 외는 N일째 큰 순 → 가나다순
function compareChips(a, b) {
  if (!a.isSeasoning && a.days !== b.days) return b.days - a.days
  return a.name.localeCompare(b.name, 'ko')
}

// 칩 + 빈 칩 -> 분류 묶음 목록 (칩이 있는 분류만, 빈 칩은 묶음 뒤)
export function buildSections(chips, emptyChips) {
  const sections = new Map()

  // 분류 묶음 찾기 (없으면 만듦)
  const sectionOf = (category) => {
    if (!sections.has(category)) {
      sections.set(category, {
        category,
        title: isSeasoning(category) ? '소스·양념' : category,
        isSeasoning: isSeasoning(category),
        chips: [],
        emptyChips: [],
      })
    }
    return sections.get(category)
  }

  chips.forEach((chip) => sectionOf(chip.category).chips.push(chip))
  emptyChips.forEach((chip) => sectionOf(chip.category).emptyChips.push(chip))

  return [...sections.values()]
    .map((section) => ({ ...section, chips: [...section.chips].sort(compareChips) }))
    .sort((a, b) => categoryRank(a.category) - categoryRank(b.category))
}
