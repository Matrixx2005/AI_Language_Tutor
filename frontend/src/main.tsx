import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource/baloo-2/600.css'
import '@fontsource/baloo-2/700.css'
import '@fontsource/baloo-2/800.css'
import '@fontsource/nunito/600.css'
import '@fontsource/nunito/700.css'
import '@fontsource/nunito/800.css'
import '@fontsource/lexend/500.css'
import '@fontsource/lexend/700.css'
import App from './App'
import { tr, uiLanguage } from './i18n.ts'
import { watchDocumentPrefs } from './lib/prefs'
import './styles.css'

document.documentElement.lang = uiLanguage
document.title = tr('Học cùng bạn — AI Language Tutor')
watchDocumentPrefs()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
