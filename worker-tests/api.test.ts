import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { Miniflare, convertV4MiniflareOptions } from 'miniflare';
import { build } from 'esbuild';
import { readFile, readdir, mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pbkdf2Sync, createHash } from 'node:crypto';
import passwordPolicy from '../src/password-policy.json';

let mf: Miniflare;
let database: D1Database;
let directory: string;
let session: string;
const password = 'test-only-strong-password';
const salt = 'test-only-salt';
const encoded = `pbkdf2_sha256$${passwordPolicy.iterations}$${salt}$${pbkdf2Sync(password, salt, passwordPolicy.iterations, 32, 'sha256').toString('base64')}`;

/** 透過真正 workerd HTTP 入口送請求，測試不以假的 D1 模擬 SQL。 */
async function request(path: string, method = 'GET', body?: unknown, options: { token?: string; internal?: string; ip?: string } = {}) {
  return mf.dispatchFetch(`https://backend.test${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json', 'X-Internal-Token': options.internal ?? 'test-internal',
      ...(options.token || session ? { Authorization: `Bearer ${options.token || session}` } : {}),
      'X-Forwarded-For': options.ip ?? '203.0.113.1',
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** 測試用 SQL 直接建立 Session，讓每個 CRUD 測試不必反覆執行昂貴密碼驗證。 */
async function newSession(overrides: { expired?: boolean; idle?: boolean; revoked?: boolean } = {}) {
  const token = crypto.randomUUID();
  const now = new Date().toISOString();
  await database.prepare(`INSERT INTO admin_sessions (id, user_id, token_hash, created_at, last_used_at, expires_at, revoked_at)
    VALUES (?, 1, ?, ?, ?, ?, ?)`).bind(crypto.randomUUID(), createHash('sha256').update(token).digest('hex'), now,
    new Date(Date.now() - (overrides.idle ? 3 * 3600000 : 0)).toISOString(),
    new Date(Date.now() + (overrides.expired ? -1000 : 86400000)).toISOString(), overrides.revoked ? now : null).run();
  return token;
}

beforeAll(async () => {
  directory = await mkdtemp(join(tmpdir(), 'studio-worker-test-'));
  const outfile = join(directory, 'worker.mjs');
  await build({ entryPoints: ['src/index.ts'], bundle: true, format: 'esm', platform: 'neutral', target: 'es2022',
    external: ['node:*'], loader: { '.yaml': 'text' }, outfile });
  mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: await readFile(outfile, 'utf8'), compatibilityDate: '2026-11-05', compatibilityFlags: ['nodejs_compat'],
    d1Databases: ['DB'], bindings: { ENVIRONMENT: 'test', INTERNAL_API_TOKENS: 'test-internal,rotated-internal', IMAGE_STORAGE: 'mock' } }));
  database = await mf.getD1Database('DB') as unknown as D1Database;
  for (const file of (await readdir('migrations')).sort()) {
    if (file === '0003_service_category.sql') {
      await database.prepare(`INSERT INTO service_items (id, name, is_active, created_at, updated_at)
        VALUES ('legacy-service', '既有服務', 0, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')`).run();
    }
    const sql = await readFile(join('migrations', file), 'utf8');
    for (const statement of sql.split('-- statement').map(s => s.trim()).filter(Boolean)) {
      await database.prepare(statement).run();
    }
  }
  await database.prepare('INSERT INTO admin_users (id, username, password) VALUES (1, ?, ?)').bind('admin', encoded).run();
  session = await newSession();
});

afterAll(async () => {
  await mf?.dispose();
  if (directory) await rm(directory, { recursive: true, force: true });
});

describe('邊界與登入', () => {
  it('健康檢查不需要金鑰', async () => {
    const response = await mf.dispatchFetch('https://backend.test/health/');
    expect(await response.json()).toEqual({ status: 'ok' });
  });
  it('public 仍要求內部金鑰，並支援金鑰輪替', async () => {
    expect((await request('/api/public/faq', 'GET', undefined, { internal: 'wrong' })).status).toBe(401);
    expect((await request('/api/public/faq', 'GET', undefined, { internal: 'rotated-internal' })).status).toBe(200);
  });
  it('管理 API 要求 Session', async () => {
    expect((await request('/api/admin/faq', 'GET', undefined, { token: 'wrong' })).status).toBe(401);
  });
  it('使用 Workers 相容的 Django PBKDF2 密碼，Session 只儲存雜湊', async () => {
    const response = await request('/api/admin/auth/login', 'POST', { username: 'admin', password });
    expect(response.status).toBe(200);
    const data = await response.json() as { token: string; expires_at: string };
    expect(data.token.length).toBeGreaterThan(32);
    const row = await database.prepare('SELECT token_hash FROM admin_sessions WHERE token_hash = ?')
      .bind(createHash('sha256').update(data.token).digest('hex')).first();
    expect(row).toBeTruthy();
    const me = await request('/api/admin/auth/me', 'GET', undefined, { token: data.token });
    expect(await me.json()).toMatchObject({ id: 1, username: 'admin', email: '' });
    expect((await request('/api/admin/auth/logout', 'POST', undefined, { token: data.token })).status).toBe(200);
    expect((await request('/api/admin/auth/me', 'GET', undefined, { token: data.token })).status).toBe(401);
  });
  it.each([{ expired: true }, { idle: true }, { revoked: true }])('拒絕失效 Session %j', async options => {
    const token = await newSession(options);
    expect((await request('/api/admin/auth/me', 'GET', undefined, { token })).status).toBe(401);
  });
  it('超限舊雜湊與不存在帳號回應一致，不回傳 500 或帳號狀態', async () => {
    await database.prepare('INSERT INTO admin_users (username, password) VALUES (?, ?)')
      .bind('legacy-admin', 'pbkdf2_sha256$1000000$legacy-salt$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=').run();
    const legacy = await request('/api/admin/auth/login', 'POST', { username: 'legacy-admin', password: 'wrong' });
    const missing = await request('/api/admin/auth/login', 'POST', { username: 'unknown-admin', password: 'wrong' });
    expect(legacy.status).toBe(400);
    expect(missing.status).toBe(400);
    expect(await legacy.json()).toEqual(await missing.json());
    expect((await database.prepare('SELECT count(*) AS n FROM admin_sessions WHERE user_id IN (SELECT id FROM admin_users WHERE username = ?)')
      .bind('legacy-admin').first<{ n: number }>())?.n).toBe(0);
  });
  it('錯誤密碼五次後封鎖第六次，換 Worker 仍保留紀錄', async () => {
    for (let i = 0; i < 5; i++) {
      expect((await request('/api/admin/auth/login', 'POST', { username: 'missing', password: 'wrong' }, { ip: '203.0.113.2' })).status).toBe(400);
    }
    const response = await request('/api/admin/auth/login', 'POST', { username: 'missing', password: 'wrong' }, { ip: '203.0.113.2' });
    expect(response.status).toBe(429);
    expect(Number(response.headers.get('Retry-After'))).toBeGreaterThan(0);
  });
  it('錯誤 JSON 與超量資料有明確回應', async () => {
    const headers = { 'Content-Type': 'application/json', 'X-Internal-Token': 'test-internal', Authorization: `Bearer ${session}` };
    expect((await mf.dispatchFetch('https://backend.test/api/admin/faq', { method: 'POST', headers, body: '{' })).status).toBe(400);
    expect((await mf.dispatchFetch('https://backend.test/api/admin/faq', { method: 'POST', headers, body: 'x'.repeat(1024 * 1024 + 1) })).status).toBe(413);
  });
});

describe('服務分類', () => {
  it('migration 回填既有服務，保留原資料並在資料庫拒絕非法代碼', async () => {
    const legacy = await (await request('/api/admin/services/legacy-service/')).json();
    expect(legacy).toMatchObject({ name: '既有服務', category: 'powder-brows', is_active: false,
      created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z' });
    await expect(database.prepare("UPDATE service_items SET category = '霧眉' WHERE id = 'legacy-service'").run()).rejects.toThrow();
    expect((await request('/api/admin/services/legacy-service/', 'DELETE')).status).toBe(204);
  });

  it.each(['', '/'])('新增預設值、分類更新與前後台回應，結尾路徑 %j', async suffix => {
    const base = `/api/admin/services${suffix}`;
    const response = await request(base, 'POST', { name: '分類測試服務' });
    expect(response.status).toBe(201);
    const created = await response.json() as { id: string; category: string };
    expect(created.category).toBe('powder-brows');
    const detail = `/api/admin/services/${created.id}${suffix}`;
    const patched = await request(detail, 'PATCH', { category: 'hairline' });
    expect(patched.status).toBe(200);
    expect(await patched.json()).toMatchObject({ category: 'hairline' });
    expect(await (await request(detail, 'PATCH', { price: '8,000' })).json()).toMatchObject({ category: 'hairline' });
    expect(await (await request(base)).json()).toEqual(expect.arrayContaining([
      expect.objectContaining({ id: created.id, category: 'hairline' }),
    ]));
    expect(await (await request(`/api/public/services${suffix}`)).json()).toEqual(expect.arrayContaining([
      expect.objectContaining({ id: created.id, category: 'hairline' }),
    ]));
    const explicit = await request(base, 'POST', { name: '髮際線', category: 'hairline' });
    expect(explicit.status).toBe(201);
    const second = await explicit.json() as { id: string; category: string };
    expect(second.category).toBe('hairline');
    for (const category of ['霧眉', 'unknown', '', null, 123]) {
      for (const [path, method] of [[base, 'POST'], [detail, 'PATCH']]) {
        const invalid = await request(path, method, { name: '服務', category });
        expect(invalid.status).toBe(400);
        expect(await invalid.json()).toMatchObject({ error_code: 'validation_error', fields: { category: expect.any(Array) } });
      }
    }
    expect(await (await request(detail)).json()).toMatchObject({ category: 'hairline' });
    expect((await database.prepare('SELECT category FROM service_items WHERE id = ?').bind(created.id)
      .first<{ category: string }>())?.category).toBe('hairline');
    expect(await (await request(detail, 'PATCH', { category: 'powder-brows' })).json()).toMatchObject({ category: 'powder-brows' });
    await request(detail, 'DELETE');
    await request(`/api/admin/services/${second.id}${suffix}`, 'DELETE');
  });
});

const fixtures = [
  { name: 'about', data: { title: '工作室', type: 'text', description: '品牌介紹' } },
  { name: 'services', data: { name: '霧眉', price: '5,000', url: 'https://example.com', images: [{ image_id: 'mock-image', title: '圖片標題', description: '圖片說明' }] } },
  { name: 'works', data: { title: '眉型作品', category: '眉部設計', images: [{ image_id: 'mock-image', image_alt: '眉型' }] } },
  { name: 'reviews', data: { title: '顧客評價', image_id: 'mock-image', image_alt: '評價' } },
  { name: 'faq', data: { question: '如何預約？', answer: '透過 LINE 預約' } },
  { name: 'banner-slides', data: { title: '首頁輪播', image_id: 'mock-image', image_alt: '輪播圖', is_active: false } },
];

describe.each(fixtures)('$name 內容完整操作', ({ name, data }) => {
  it('新增、讀取、部分修改、上下架、排序、刪除，維持前端格式', async () => {
    const base = `/api/admin/${name}`;
    const created = await request(base, 'POST', { ...data, is_active: false });
    expect(created.status).toBe(201);
    const first = await created.json() as Record<string, any>;
    expect(first.id).toMatch(/^[0-9a-f-]{36}$/);
    expect(first.is_active).toBe(false);
    expect((await request(`${base}/${first.id}`)).status).toBe(200);
    const patch = await request(`${base}/${first.id}`, 'PATCH', { sort_order: 7, id: 'overwrite', created_at: 'overwrite' });
    const patched = await patch.json() as Record<string, any>;
    expect(patched.id).toBe(first.id);
    expect(patched.created_at).toBe(first.created_at);
    expect(patched.is_active).toBe(false);
    for (const key of Object.keys(data)) expect(patched[key]).toEqual(first[key]);
    expect((await request(`${base}/${first.id}`, 'PATCH', { is_active: true })).status).toBe(200);
    const publicRows = await (await request(`/api/public/${name}`)).json() as Record<string, any>[];
    const publicRow = publicRows.find(row => row.id === first.id)!;
    expect(publicRow).toBeTruthy();
    expect(publicRow).not.toHaveProperty('is_active');
    expect(publicRow).not.toHaveProperty('created_at');
    const second = await (await request(base, 'POST', { ...data, is_active: false })).json() as Record<string, any>;
    expect((await request(`${base}/reorder`, 'POST', { ids: [second.id, first.id] })).status).toBe(200);
    const sorted = await (await request(base)).json() as Record<string, any>[];
    expect(sorted.find(row => row.id === second.id)?.sort_order).toBe(0);
    expect(sorted.find(row => row.id === first.id)?.sort_order).toBe(1);
    if (name === 'banner-slides') {
      // 保留一張啟用圖後，才可刪除此圖。
      await request(`${base}/${second.id}`, 'PATCH', { is_active: true });
    }
    const deleted = await request(`${base}/${first.id}`, 'DELETE');
    expect(deleted.status).toBe(204);
    expect(await deleted.text()).toBe('');
    expect((await request(`${base}/${first.id}`)).status).toBe(404);
  });
});

describe('資料完整性', () => {
  it('只回傳上架內容，SQLite JSON 正確還原', async () => {
    const rows = await (await request('/api/public/services')).json() as Record<string, any>[];
    expect(rows).toEqual([]);
    const admin = await (await request('/api/admin/services')).json() as Record<string, any>[];
    expect(Array.isArray(admin[0].images)).toBe(true);
  });
  it('排序遇到不存在或重複 ID 不會部分修改', async () => {
    const rows = await (await request('/api/admin/faq')).json() as Record<string, any>[];
    const id = rows[0].id;
    const before = rows[0].sort_order;
    expect((await request('/api/admin/faq/reorder', 'POST', { ids: [crypto.randomUUID(), id] })).status).toBe(400);
    expect((await request('/api/admin/faq/reorder', 'POST', { ids: [id, id] })).status).toBe(400);
    const after = await (await request(`/api/admin/faq/${id}`)).json() as Record<string, any>;
    expect(after.sort_order).toBe(before);
    expect((await database.prepare('SELECT count(*) AS n FROM reorder_checks').first<{ n: number }>())?.n).toBe(0);
  });
  it('輪播最後一張不可停用或刪除，第七張不可啟用', async () => {
    const rows = await (await request('/api/public/banner-slides')).json() as Record<string, any>[];
    expect(rows).toHaveLength(1);
    const id = rows[0].id;
    const response = await request(`/api/admin/banner-slides/${id}`, 'PATCH', { is_active: false });
    expect(response.status).toBe(400);
    expect(await response.json()).toMatchObject({ error_code: 'last_active_slide' });
    expect((await request(`/api/admin/banner-slides/${id}`, 'DELETE')).status).toBe(400);
    for (let i = 0; i < 5; i++) {
      expect((await request('/api/admin/banner-slides', 'POST', { title: `輪播${i}`, image_id: 'mock-image', image_alt: '圖片', is_active: true })).status).toBe(201);
    }
    expect((await request('/api/admin/banner-slides', 'POST', { title: '第七張', image_id: 'mock-image', image_alt: '圖片', is_active: true })).status).toBe(400);
    expect((await (await request('/api/public/banner-slides')).json() as unknown[]).length).toBe(6);
  });
  it('空白必填、分類與圖片結構皆驗證', async () => {
    for (const [name, body] of [
      ['faq', { question: ' ', answer: '回答' }], ['works', { title: '作品', category: '不存在' }],
      ['about', { type: 'image', image_id: '' }], ['services', { name: '服務', images: [{ image_id: '' }] }],
    ] as const) {
      expect((await request(`/api/admin/${name}`, 'POST', body)).status).toBe(400);
    }
  });
  it('首頁文案修改保留未變動的 subtitle，並留下快取工作', async () => {
    const old = await (await request('/api/public/hero-settings')).json() as Record<string, any>;
    const patched = await request('/api/admin/hero-settings', 'PATCH', { brand_name: '新品牌\nCreate Studio' });
    expect(patched.status).toBe(200);
    expect(await patched.json()).toMatchObject({ brand_name: '新品牌\nCreate Studio', subtitle: old.subtitle });
    const jobs = await database.prepare("SELECT tags FROM revalidation_jobs WHERE tags LIKE '%hero-settings%'").all();
    expect(jobs.results.length).toBeGreaterThan(0);
  });
  it('保留圖片上傳回應格式', async () => {
    const response = await request('/api/admin/images/upload-url', 'POST');
    expect(response.status).toBe(200);
    expect(await response.json()).toMatchObject({ upload_url: expect.any(String), image_id: expect.stringContaining('mock-img-') });
  });
  it('任意表名與不存在的資源回傳 404', async () => {
    expect((await request('/api/public/admin_users')).status).toBe(404);
  });
});
