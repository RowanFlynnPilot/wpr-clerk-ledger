import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Relative base so the build works at /wpr-clerk-ledger/ on Pages and locally.
export default defineConfig({ base: './', plugins: [react()] })
