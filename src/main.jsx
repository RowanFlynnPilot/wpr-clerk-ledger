import React from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/fraunces'
import '@fontsource-variable/public-sans'
import '@fontsource-variable/jetbrains-mono'
import './styles.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(<App />)

// Tell a parent page how tall the content is so its iframe can fit it. The
// body's own height is measured, not the document's scroll height: inside a
// tall iframe the scroll height never drops below the frame, so it could not shrink.
new ResizeObserver(() => {
  window.parent.postMessage(
    { source: 'wpr-clerk-ledger', height: Math.ceil(document.body.getBoundingClientRect().height) },
    '*',
  )
}).observe(document.body)
