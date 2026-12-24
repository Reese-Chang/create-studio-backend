import { Hono } from 'hono';
import type { AppEnv, Env } from './types';
import { internalAuth, adminAuth } from './security';
import { authRoutes } from './auth';
import { ApiError, errorResponse } from './errors';
import { listContent, getContent, saveContent, deleteContent, reorderContent, getHero, updateHero } from './content';
import { generateUploadUrl } from './images';
import { scheduledMaintenance } from './revalidation';
import schema from '../openapi.yaml';

const app = new Hono<AppEnv>();

/** 每個回應都禁止瀏覽器共享快取，前台快取由 Next.js tags 管理。 */
app.use('*', async (c, next) => {
  await next();
  c.header('X-Content-Type-Options', 'nosniff');
  c.header('Cache-Control', 'no-store');
  c.header('X-Frame-Options', 'DENY');
});
app.onError(errorResponse);
app.notFound(() => { throw new ApiError(404, 'not_found', '找不到請求的資源'); });

app.get('/health/', c => c.json({ status: 'ok' }));
// 保留前端 codegen 使用的規格網址；規格檔繼續以版本控制管理。
app.get('/schema/', c => c.body(schema, 200, { 'Content-Type': 'application/yaml; charset=utf-8' }));
app.get('/schema/docs/', c => c.html(`<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
  <title>Create Studio API</title><h1>Create Studio API</h1>
  <p>後端由 Cloudflare Workers 執行，資料儲存在 D1。</p>
  <p><a href="/schema/">下載 OpenAPI 規格</a></p>
  <p>API 需由 Next.js 伺服器攜帶內部金鑰呼叫，管理操作另需登入憑證。</p></html>`));
app.use('/api/*', internalAuth);
app.use('/api/admin/*', adminAuth);
app.route('/api/admin/auth', authRoutes);
app.get('/api/public/hero-settings', getHero);
app.get('/api/admin/hero-settings', getHero);
app.patch('/api/admin/hero-settings', updateHero);
app.post('/api/admin/images/upload-url', async c => {
  let mediaType: 'image' | 'video' = 'image';
  try {
    const raw = await c.req.text();
    if (raw) {
      const parsed = JSON.parse(raw) as { media_type?: unknown };
      if (parsed.media_type === 'video') mediaType = 'video';
      else if (parsed.media_type !== undefined && parsed.media_type !== 'image') {
        throw new ApiError(400, 'validation_error', '輸入資料有誤，請檢查後重試', {
          media_type: ['media_type 僅支援 image 或 video'],
        });
      }
    }
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw new ApiError(400, 'parse_error', 'JSON 格式不正確');
  }
  return c.json(await generateUploadUrl(c.env, mediaType));
});
// 服務 API 同時接受既有路徑及結尾斜線，直接處理 POST／PATCH 而不重新導向。
app.get('/api/public/services/', c => listContent(c, 'services', true));
app.get('/api/admin/services/', c => listContent(c, 'services', false));
app.post('/api/admin/services/', c => saveContent(c, 'services'));
app.post('/api/admin/services/reorder/', c => reorderContent(c, 'services'));
app.get('/api/admin/services/:id/', c => getContent(c, 'services', c.req.param('id')));
app.patch('/api/admin/services/:id/', c => saveContent(c, 'services', c.req.param('id')));
app.delete('/api/admin/services/:id/', c => deleteContent(c, 'services', c.req.param('id')));
app.get('/api/public/:resource', c => listContent(c, c.req.param('resource'), true));
app.get('/api/admin/:resource', c => listContent(c, c.req.param('resource'), false));
app.post('/api/admin/:resource', c => saveContent(c, c.req.param('resource')));
app.post('/api/admin/:resource/reorder', c => reorderContent(c, c.req.param('resource')));
app.get('/api/admin/:resource/:id', c => getContent(c, c.req.param('resource'), c.req.param('id')));
app.patch('/api/admin/:resource/:id', c => saveContent(c, c.req.param('resource'), c.req.param('id')));
app.delete('/api/admin/:resource/:id', c => deleteContent(c, c.req.param('resource'), c.req.param('id')));

/** Workers 入口：fetch 接 HTTP 請求，scheduled 接每五分鐘的維護工作。 */
export default {
  fetch: app.fetch,
  scheduled(_event: ScheduledController, env: Env, ctx: ExecutionContext): void {
    ctx.waitUntil(scheduledMaintenance(env));
  },
};
