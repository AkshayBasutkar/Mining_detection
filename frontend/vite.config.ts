import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { resolve } from 'path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    // Plugin to handle CommonJS modules in Cesium dependencies
    {
      name: 'fix-mersenne-twister',
      configureServer(server) {
        server.middlewares.use((req, res, next) => {
          // Handle mersenne-twister module
          if (req.url?.includes('mersenne-twister')) {
            // Let Vite handle it normally
            next();
          } else {
            next();
          }
        });
      },
    },
  ],
  resolve: {
    alias: {
      cesium: resolve(__dirname, 'node_modules/cesium'),
      // Fix for mersenne-twister CommonJS module
      'mersenne-twister': resolve(__dirname, 'node_modules/mersenne-twister'),
    },
    dedupe: ['cesium'],
  },
  optimizeDeps: {
    // Don't exclude cesium - let Vite optimize it and its dependencies
    esbuildOptions: {
      // Handle CommonJS modules
      mainFields: ['module', 'main'],
    },
  },
  build: {
    commonjsOptions: {
      include: [/node_modules/],
      transformMixedEsModules: true,
      // Handle mersenne-twister and other CommonJS modules
      requireReturnsDefault: 'auto',
    },
    rollupOptions: {
      output: {
        manualChunks: {
          cesium: ['cesium'],
        },
      },
    },
  },
  server: {
    fs: {
      // Allow serving files from node_modules for Cesium assets
      allow: ['..'],
    },
  },
})
