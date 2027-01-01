import React from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/fraunces'
import '@fontsource-variable/public-sans'
import '@fontsource-variable/jetbrains-mono'
import './styles.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(<App />)

// Tell a parent page how tall we are so its iframe can fit the content.
new ResizeObserver(() => {
  window.parent.postMessage(
    { source: 'wpr-clerk-ledger', height: document.documentElement.scrollHeight },
    '*',
  )
}).observe(document.documentElement)
