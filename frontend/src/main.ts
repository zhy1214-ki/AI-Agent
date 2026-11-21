import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'element-plus/es/components/table/style/css'
import 'element-plus/es/components/drawer/style/css'
import 'element-plus/es/components/alert/style/css'
import 'element-plus/es/components/message/style/css'
import './assets/style.css'
import App from './App.vue'
import { router } from './router'

createApp(App).use(createPinia()).use(router).mount('#app')
