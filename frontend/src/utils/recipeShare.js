/*
 * 공유하기에 쓰는 함수 모음입니다. (REC-09)
 * 카카오톡 공유는 카카오 JavaScript SDK를 쓰고, 키(VITE_KAKAO_JS_KEY)가 없으면 쓰지 않습니다.
 * 키는 화면에 그대로 드러나는 공개용 값이라, 카카오 개발자 사이트에 등록한 도메인에서만 동작합니다.
 */

const KAKAO_KEY = import.meta.env.VITE_KAKAO_JS_KEY
const KAKAO_SDK_URL = 'https://t1.kakaocdn.net/kakao_js_sdk/2.8.5/kakao.min.js'

export const hasKakaoKey = Boolean(KAKAO_KEY)

let kakaoLoading = null // SDK를 불러오는 Promise (여러 번 열어도 한 번만 불러옴)

// 카카오 SDK 불러오기 (공유하기를 처음 열 때만, 실패하면 다음에 다시 시도)
export function loadKakao() {
  if (kakaoLoading) return kakaoLoading
  kakaoLoading = new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = KAKAO_SDK_URL
    script.onload = () => {
      window.Kakao.init(KAKAO_KEY)
      resolve()
    }
    script.onerror = () => {
      script.remove()
      kakaoLoading = null
      reject(new Error('카카오톡 공유를 불러오지 못했어요.'))
    }
    document.head.append(script)
  })
  return kakaoLoading
}

// 카카오톡으로 보내기 (loadKakao가 끝난 뒤, 버튼을 누른 순간에 불러야 새 창이 막히지 않음)
// content: { title, description, url, imageUrl(없으면 글자만 보냄) }
export function shareToKakao({ title, description, url, imageUrl }) {
  const link = { mobileWebUrl: url, webUrl: url }
  const buttons = [{ title: '레시피 보기', link }]
  if (imageUrl) {
    window.Kakao.Share.sendDefault({
      objectType: 'feed',
      content: { title, description, imageUrl, link },
      buttons,
    })
    return
  }
  window.Kakao.Share.sendDefault({
    objectType: 'text',
    text: `${title}\n${description}`.slice(0, 200), // 글자 메시지는 200자까지
    link,
    buttons,
  })
}

// 메일 앱을 여는 주소 (제목과 내용이 채워진 새 메일)
export function getMailLink({ title, description, url }) {
  const subject = encodeURIComponent(`[레시피] ${title}`)
  const body = encodeURIComponent(`${title}\r\n${description}\r\n\r\n${url}`)
  return `mailto:?subject=${subject}&body=${body}`
}

// 다른 서비스의 글쓰기 창 주소 (글과 주소가 채워진 채로 열림, 페이스북은 주소만 받음)
export function getSocialLinks({ title, url }) {
  const text = encodeURIComponent(title)
  const link = encodeURIComponent(url)
  return {
    facebook: `https://www.facebook.com/sharer/sharer.php?u=${link}`,
    threads: `https://www.threads.net/intent/post?text=${text}&url=${link}`,
    x: `https://x.com/intent/post?text=${text}&url=${link}`,
  }
}
