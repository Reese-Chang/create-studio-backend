import { afterAll, beforeAll, expect, it } from 'vitest';
import { Miniflare, convertV4MiniflareOptions } from 'miniflare';
import { build } from 'esbuild';
import { readFile, readdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';

let workerScript: string;
const workers: Miniflare[] = [];
const token = 'test-session-service-integration';
const requests: { url: string; method: string; headers: Headers; body?: string }[] = [];

beforeAll(async () => {
  const bundle = await build({ entryPoints: ['src/index.ts'], bundle: true, write: false, format: 'esm',
    platform: 'neutral', external: ['node:*'], loader: { '.yaml': 'text' } });
  workerScript = bundle.outputFiles[0].text;
});

afterAll(async () => { await Promise.all(workers.map(worker => worker.dispose())); });

/** 使用真正 Worker + D1，僅將圖片與 Next.js 外部網路替換為可檢查的服務。 */
async function createWorker(bindings: Record<string, string>, mode: 'r2' | 'images' | 'failure' | 'retry' = 'r2') {
  let recovered = false;
  const mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: workerScript,
    compatibilityDate: '2026-11-05', compatibilityFlags: ['nodejs_compat'], d1Databases: ['DB'],
    bindings: { ENVIRONMENT: 'production', INTERNAL_API_TOKENS: 'internal', ...bindings },
    outboundService: async request => {
      const url = new URL(request.url);
      const body = request.method === 'POST' ? await request.text() : undefined;
      requests.push({ url: request.url, method: request.method, headers: new Headers(request.headers), body });
      if (mode === 'failure') return new Response('', { status: 503 });
      if (mode === 'retry' && !recovered) return new Response('', { status: 503 });
      if (url.pathname.endsWith('/direct_upload')) return Response.json({ success: true, result: { id: 'image-1', uploadURL: 'https://upload.imagedelivery.net/direct' } });
      if (mode === 'images') return Response.json({ success: true, result: { draft: false } });
      return new Response(null, { status: 200 });
    },
  }));
  workers.push(mf);
  const db = await mf.getD1Database('DB');
  for (const file of (await readdir('migrations')).sort()) {
    for (const sql of (await readFile(`migrations/${file}`, 'utf8')).split('-- statement').map(x => x.trim()).filter(Boolean)) {
      await db.prepare(sql).run();
    }
  }
  await db.prepare("INSERT INTO admin_users (id, username, password) VALUES (1, 'test', 'unused')").run();
  const now = new Date().toISOString();
  await db.prepare('INSERT INTO admin_sessions (id, user_id, token_hash, created_at, last_used_at, expires_at) VALUES (?, 1, ?, ?, ?, ?)')
    .bind(crypto.randomUUID(), createHash('sha256').update(token).digest('hex'), now, now, new Date(Date.now() + 86400000).toISOString()).run();
  return { mf, db, recover: () => { recovered = true; } };
}

function api(mf: Miniflare, path: string, body?: unknown) {
  return mf.dispatchFetch(`https://backend.test${path}`, { method: 'POST', headers: {
    'X-Internal-Token': 'internal', Authorization: `Bearer ${token}`, 'Content-Type': 'application/json',
  }, body: body === undefined ? undefined : JSON.stringify(body) });
}

const r2 = { IMAGE_STORAGE: 'r2', R2_ACCOUNT_ID: 'test-account', R2_ACCESS_KEY_ID: 'test-access',
  R2_SECRET_ACCESS_KEY: 'test-secret', R2_BUCKET_NAME: 'test-bucket' };

it('正式環境拒絕 mock 與未設定的圖片服務', async () => {
  for (const IMAGE_STORAGE of ['mock', 'r2']) {
    const { mf } = await createWorker({ IMAGE_STORAGE });
    const response = await api(mf, '/api/admin/images/upload-url');
    expect(response.status).toBe(502);
    expect(await response.json()).toMatchObject({ error_code: 'cloudflare_service_error' });
  }
});

it('R2 簽章網址包含 PUT 所需簽章與 30 分鐘期限，儲存時 HEAD 驗證', async () => {
  const { mf } = await createWorker(r2);
  const upload = await api(mf, '/api/admin/images/upload-url');
  expect(upload.status).toBe(200);
  const data = await upload.json() as { upload_url: string; image_id: string };
  const url = new URL(data.upload_url);
  expect(url.hostname).toBe('test-account.r2.cloudflarestorage.com');
  expect(url.pathname).toBe(`/test-bucket/${data.image_id}`);
  expect(url.searchParams.get('X-Amz-Expires')).toBe('1800');
  expect(url.searchParams.get('X-Amz-Signature')).toMatch(/^[0-9a-f]{64}$/);
  const response = await api(mf, '/api/admin/reviews', { image_id: data.image_id });
  expect(response.status).toBe(201);
  expect(requests.some(request => request.method === 'HEAD' && request.url.includes(data.image_id))).toBe(true);
});

it('Images 沿用 POST 上傳格式並驗證完成的圖片', async () => {
  const { mf } = await createWorker({ IMAGE_STORAGE: 'images', CLOUDFLARE_ACCOUNT_ID: 'test-account', CLOUDFLARE_IMAGES_API_TOKEN: 'test-images-secret' }, 'images');
  const response = await api(mf, '/api/admin/images/upload-url');
  expect(await response.json()).toEqual({ upload_url: 'https://upload.imagedelivery.net/direct', image_id: 'image-1' });
  expect((await api(mf, '/api/admin/reviews', { image_id: 'image-1' })).status).toBe(201);
});

it('圖片服務失敗不會寫入內容', async () => {
  const { mf, db } = await createWorker(r2, 'failure');
  expect((await api(mf, '/api/admin/reviews', { image_id: 'failed-image' })).status).toBe(502);
  expect((await db.prepare('SELECT count(*) AS n FROM review_items').first<{ n: number }>())?.n).toBe(0);
});

it('快取通知失敗保留工作，排程恢復後送達並清除', async () => {
  const { mf, db, recover } = await createWorker({ IMAGE_STORAGE: 'r2',
    NEXT_REVALIDATE_URL: 'https://frontend.test/api/revalidate', REVALIDATE_SECRET: 'test-revalidate-secret' }, 'retry');
  expect((await api(mf, '/api/admin/faq', { question: '如何預約？', answer: 'LINE' })).status).toBe(201);
  const worker = await mf.getWorker();
  await worker.scheduled({ cron: '*/5 * * * *' });
  const pending = await db.prepare('SELECT attempts FROM revalidation_jobs').first<{ attempts: number }>();
  expect(pending?.attempts).toBeGreaterThan(0);
  recover();
  await worker.scheduled({ cron: '*/5 * * * *' });
  expect((await db.prepare('SELECT count(*) AS n FROM revalidation_jobs').first<{ n: number }>())?.n).toBe(0);
  const notification = requests.find(request => request.url === 'https://frontend.test/api/revalidate');
  expect(notification?.headers.get('X-Revalidate-Secret')).toBe('test-revalidate-secret');
  expect(JSON.parse(notification?.body || '{}')).toEqual({ tags: ['faq'] });
});
