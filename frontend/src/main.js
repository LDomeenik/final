import './assets/styles/bootstrap.scss'
import './assets/styles/main.css'
import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'

const app = createApp(App)

app.use(createPinia())
app.use(router)

// 첫 화면 파일을 받은 뒤에 그려서, 그 사이 빈 화면이 보이지 않게 함
router.isReady().finally(() => app.mount('#app'))
