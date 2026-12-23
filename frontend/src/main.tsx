import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './shared/tokens.css'

const container = document.getElementById('root')
if (!container) {
  throw new Error('Interview OS root element #root is missing')
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
