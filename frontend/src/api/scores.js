/*
 * 점수 API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /rankings/region/ -> { week, week_start, week_end, is_settling, region, participant_cnt, results, my_rank, my_status }
// params: { week: 'this' | 'last', region_code } (둘 다 선택, 지역을 안 보내면 내 활동 지역)
// is_settling: 월요일 0시~5시 점수 집계 중인지 (이때 "이번 주"는 아직 지난주)
// results: [{ rank, user: { id, nickname, profile_image_url }, score, is_me }] (상위 50명)
// my_rank: { rank, score, next_rank, points_to_next }, 순위에 없으면 null이고 이유는 my_status
export async function fetchRegionRanking(params) {
  const { data } = await client.get('/rankings/region/', { params })
  return data
}

// GET /badges/ -> { results: 내 뱃지 전체 (못 받은 뱃지도 포함), equipped: 프로필에 보이는 업적 뱃지 코드 }
// results: [{ code, name, description, icon, category, badge_type, bonus_points, is_earned, earned_count, last_earned_at, progress: { current, target } }]
// category: recipe(요리를 연결한 글에 표시) | feature(도감) | achievement(프로필에 붙임)
// is_earned: 한 번만 받는 뱃지는 받은 적이 있는지, 주마다 받는 뱃지는 이번 주에 받았는지
export async function fetchBadges() {
  const { data } = await client.get('/badges/')
  return data
}

// PUT /badges/equipped/ -> 프로필에 붙인 뱃지 코드 (받은 업적 뱃지 3개까지, 고른 순서대로)
export async function equipBadges(codes) {
  const { data } = await client.put('/badges/equipped/', { codes })
  return data.equipped
}

// GET /scores/weekly/ -> 이번 주 점수 요약
// { week_start, week_end, is_settling, current_score, gauge, is_full, daily, recent_events, challenge }
// gauge: 0~100 (점수가 100을 넘어도 100), is_full: 100점 이상인지
// daily: 월~일 7개 [{ date, score }] (그날까지의 누적, 아직 오지 않은 날은 null)
// recent_events: 점수 내역과 같은 모양으로 최근 5개, challenge: { cooked_days, target_days }
export async function fetchWeeklyScore() {
  const { data } = await client.get('/scores/weekly/')
  return data
}

// GET /users/me/score-events/ -> { results, next, has_next } (최신순 20개씩)
// results: [{ score_event_id, delta, reason, rule_code, effective_date, created_at }]
export async function fetchScoreEvents(cursor) {
  const { data } = await client.get('/users/me/score-events/', { params: { cursor } })
  return data
}
