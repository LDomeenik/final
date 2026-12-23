/*
 * 로그인에 성공했을 때 열린 냉장고 안으로 들어가는 전환 효과입니다.
 * 로그인 화면(소셜 로그인은 돌아오는 화면)의 냉장고 그림 위에 같은 장면의 영상을 겹쳐 화면 전체로 키우고, 내 재료 화면이 드러나게 합니다.
 * 영상을 쓸 수 없으면(움직임 줄이기 설정, 아직 받지 못함) 효과 없이 바로 이동하도록 화면에서 처리합니다.
 */

import desktopVideoUrl from '@/assets/images/fridge-enter.mp4'
import mobileVideoUrl from '@/assets/images/fridge-enter-mobile.mp4'

// 영상 길이(초)와, 전체 중 어느 시점에 무엇을 하는지 (0: 시작, 1: 끝)
const DURATION = 1.6
const COVERED = 0.4 // 영상이 화면을 다 덮음 → 이때 뒤에서 화면을 바꿈
const VIDEO_FADE_START = 0.74 // 영상이 흐려지기 시작
const VIDEO_FADE_END = 0.86
const REVEAL_START = 0.84 // 내 재료 화면이 드러나기 시작

// 영상이 멈춰도(절전 등) 화면이 가려진 채 남지 않게, 이 시간(ms)이 지나면 끝냄
const TIME_LIMIT = 4000

// 로그인 화면을 열 때 영상을 미리 받아 둠 (움직임 줄이기 설정이면 null)
export function createEntranceVideo() {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return null

  const video = document.createElement('video')
  video.muted = true // 소리가 없는 영상만 자동으로 재생할 수 있음
  video.playsInline = true // 아이폰에서 전체 화면 재생기로 바뀌지 않게
  video.preload = 'auto'
  video.src = window.innerWidth < 768 ? mobileVideoUrl : desktopVideoUrl
  return video
}

// 바로 재생할 만큼 받았는지
export function isEntranceReady(video) {
  return video !== null && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA
}

// 끊기지 않고 재생할 수 있을 때까지 잠깐 기다림 (소셜 로그인은 돌아온 뒤에야 영상을 받기 시작함)
export function waitForEntrance(video, limit = 1500) {
  if (video === null || video.readyState === HTMLMediaElement.HAVE_ENOUGH_DATA)
    return Promise.resolve()
  return new Promise((resolve) => {
    video.addEventListener('canplaythrough', resolve, { once: true })
    setTimeout(resolve, limit)
  })
}

// 전환 재생
// picture: 냉장고가 놓인 배경 칸, image: 냉장고 그림, onCovered: 화면이 다 가려졌을 때 할 일 (화면 이동)
export function playEntrance(video, picture, image, onCovered) {
  const screenWidth = window.innerWidth
  const screenHeight = window.innerHeight
  const pictureBox = picture.getBoundingClientRect()
  const imageBox = image.getBoundingClientRect()

  // 영상(가로 3 : 세로 4)이 화면을 덮는 크기. 큰 크기로 두고 줄여서 시작해야 확대해도 흐려지지 않음
  const scale = Math.max(screenWidth / imageBox.width, screenHeight / imageBox.height) * 1.01
  const videoWidth = imageBox.width * scale
  const videoHeight = imageBox.height * scale

  const stage = document.createElement('div')
  stage.className = 'fridge-entrance'
  stage.setAttribute('aria-hidden', 'true')
  video.style.width = `${videoWidth}px`
  video.style.height = `${videoHeight}px`
  stage.append(video)

  let isCovered = false
  let isFinished = false

  function cover() {
    if (isCovered) return
    isCovered = true
    onCovered()
  }

  function finish() {
    if (isFinished) return
    isFinished = true
    clearTimeout(timer)
    cover()
    stage.remove()
  }

  // progress(0~1) 시점의 모습
  function paint(progress) {
    const grown = easeInOut(Math.min(1, progress / COVERED))

    // 그림 자리에서 시작해 화면 가운데로 커짐
    const x = between(imageBox.left, (screenWidth - videoWidth) / 2, grown)
    const y = between(imageBox.top, (screenHeight - videoHeight) / 2, grown)
    video.style.transform = `translate(${x}px, ${y}px) scale(${between(1 / scale, 1, grown)})`

    // 보이는 범위도 배경 칸에서 화면 전체로 넓어짐
    const top = between(pictureBox.top, 0, grown)
    const right = between(screenWidth - pictureBox.right, 0, grown)
    const bottom = between(screenHeight - pictureBox.bottom, 0, grown)
    const left = between(pictureBox.left, 0, grown)
    stage.style.clipPath = `inset(${top}px ${right}px ${bottom}px ${left}px)`

    if (progress >= COVERED) {
      cover()
      stage.classList.add('is-covered') // 영상이 흐려질 때 비치는 색을 페이지 배경색으로
    }
    const faded = (progress - VIDEO_FADE_START) / (VIDEO_FADE_END - VIDEO_FADE_START)
    video.style.opacity = 1 - clamp(faded)
    stage.style.opacity = 1 - clamp((progress - REVEAL_START) / (1 - REVEAL_START))
  }

  function tick() {
    if (isFinished) return
    const progress = video.ended ? 1 : Math.min(1, video.currentTime / DURATION)
    paint(progress)
    if (progress < 1) requestAnimationFrame(tick)
    else finish()
  }

  const timer = setTimeout(finish, TIME_LIMIT)
  paint(0)
  document.body.append(stage)
  video.play().then(tick, finish) // 재생이 막히면 바로 이동
}

// 두 값 사이의 위치 (ratio 0: from, 1: to)
function between(from, to, ratio) {
  return from + (to - from) * ratio
}

function clamp(value) {
  return Math.min(1, Math.max(0, value))
}

// 천천히 시작해서 천천히 멈추는 움직임
function easeInOut(ratio) {
  if (ratio < 0.5) return 4 * ratio ** 3
  return 1 - (-2 * ratio + 2) ** 3 / 2
}
