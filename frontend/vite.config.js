import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/policies': 'http://localhost:8000',
      '/structured': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
    },
  },
});
