import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// App instalable (PWA): el beneficiario tiene el ícono de la Fundación en su teléfono y entra por /app.
// - Páginas: siempre primero de internet (cada publicación en Vercel se ve al abrir la app); el index.html
//   guardado solo se usa sin conexión, y entonces la app muestra «Sin conexión».
// - No guarda datos personales: la API (otro dominio) y los archivos de Firebase nunca pasan por el caché.
// - El service worker se registra con /registerSW.js y toma el control sin recargar la página abierta.
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: 'script-defer',
      includeAssets: ['icons/apple-touch-icon.png', 'icons/favicon-64.png'],
      manifest: {
        id: '/app',
        name: 'Fundación V.I.D.A. Plena',
        short_name: 'Vida Plena',
        description: 'Portal del beneficiario de la Fundación V.I.D.A. Plena',
        lang: 'es',
        start_url: '/app',
        scope: '/',
        display: 'standalone',
        orientation: 'portrait',
        background_color: '#FFFFFF',
        theme_color: '#1F6B2C',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
          { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,png,svg,ico,webmanifest}'],
        maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
        cleanupOutdatedCaches: true,
        // Cada versión nueva toma el control enseguida (sin esperar a que se cierren todas las pestañas).
        skipWaiting: true,
        clientsClaim: true,
        navigateFallback: null,
        runtimeCaching: [
          {
            urlPattern: ({ request, sameOrigin }) => sameOrigin && request.mode === 'navigate',
            handler: 'NetworkFirst',
            options: {
              cacheName: 'paginas',
              networkTimeoutSeconds: 6,
              expiration: { maxEntries: 20 },
              precacheFallback: { fallbackURL: 'index.html' },
            },
          },
        ],
      },
    }),
  ],
  test: {
    environment: 'jsdom',
    globals: true,
    // Desde Node 25 el localStorage propio de Node tapa el de jsdom y queda indefinido en las pruebas.
    poolOptions: {
      forks: {
        execArgv: Number(process.versions.node.split('.')[0]) >= 22 ? ['--no-experimental-webstorage'] : [],
      },
    },
  },
})
