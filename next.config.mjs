import { fileURLToPath } from 'node:url';
const backend = process.env.QUICKBASKET_BACKEND_URL || 'http://127.0.0.1:8000';
export default {
  agentRules: false,
  experimental: { agentUpgrade: false },
  turbopack: { root: fileURLToPath(new URL('.', import.meta.url)) },
  async rewrites() { return [{ source: '/api/:path*', destination: `${backend}/api/:path*` }]; },
};
