import type { Context } from 'hono';
import type { AppEnv, Row } from './types';
import { resources, type ResourceName, validate, readJson, reorderSchema, heroSchema } from './validation';
import { ApiError } from './errors';
import { verifyImage } from './images';
import { revalidationJob, flushRevalidation } from './revalidation';

/** 從固定白名單取得表名，使用者無法提供任意 SQL 表名。 */
export function resource(name: string): (typeof resources)[ResourceName] {
  if (!Object.hasOwn(resources, name)) throw new ApiError(404, 'not_found', '找不到請求的資源');
  return resources[name as ResourceName];
}

/** 將 SQLite 的 0/1、JSON 文字轉回前端預期的布林與陣列。 */
export function serialize(row: Row, publicOnly = false): Row {
  const result = { ...row };
  if ('is_active' in result) result.is_active = Boolean(result.is_active);
  if (typeof result.images === 'string') result.images = JSON.parse(result.images);
  if (publicOnly) {
    delete result.is_active;
    delete result.created_at;
    delete result.updated_at;
  }
  return result;
}

/** 取出單筆內容，找不到就回傳標準 404。 */
async function findItem(c: Context<AppEnv>, table: string, id: string): Promise<Row> {
  const row = await c.env.DB.prepare(`SELECT * FROM ${table} WHERE id = ?`).bind(id).first<Row>();
  if (!row) throw new ApiError(404, 'not_found', '找不到請求的資源');
  return serialize(row);
}

/** 列出內容；前台只回傳已上架項目，後台回傳全部項目。 */
export async function listContent(c: Context<AppEnv>, name: string, publicOnly: boolean): Promise<Response> {
  const { table } = resource(name);
  const result = await c.env.DB.prepare(`SELECT * FROM ${table} ${publicOnly ? 'WHERE is_active = 1' : ''} ORDER BY sort_order, created_at, id`).all<Row>();
  return c.json(result.results.map(row => serialize(row, publicOnly)));
}

/** 後台讀取單筆內容，供編輯表單使用。 */
export async function getContent(c: Context<AppEnv>, name: string, id: string): Promise<Response> {
  return c.json(await findItem(c, resource(name).table, id));
}

/** 檢查跨欄位規則及本次新增／變更的圖片，避免純文字修改被舊圖片阻擋。 */
async function validateContentImages(c: Context<AppEnv>, name: string, data: Row, changed: Row): Promise<void> {
  if (name === 'about') {
    const field = data.type === 'text' ? 'title' : 'image_id';
    if (!data[field]) throw new ApiError(400, 'validation_error', '輸入資料有誤', { [field]: ['此類型的內容必須填寫此欄位'] });
  }
  if (changed.image_id) await verifyImage(c.env, String(changed.image_id));
  if (Array.isArray(changed.images)) {
    for (const image of changed.images as Array<{ image_id: string }>) await verifyImage(c.env, image.image_id);
  }
}

/** 將 JS 欄位值轉成可綁定的 SQLite 值。 */
function sqlValue(value: unknown): string | number | null {
  if (typeof value === 'boolean') return Number(value);
  if (typeof value === 'number' || typeof value === 'string') return value;
  if (value === null) return null;
  return JSON.stringify(value);
}

/** 新增或部分更新內容，與快取通知工作一起原子提交。 */
export async function saveContent(c: Context<AppEnv>, name: string, id?: string): Promise<Response> {
  const config = resource(name);
  const old = id ? await findItem(c, config.table, id) : undefined;
  const input = await readJson(c.req.raw);
  // PATCH 合併既有值後驗證，避免預設值覆寫未修改的欄位。
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new ApiError(400, 'validation_error', '請提供物件格式');
  const data = validate(config.schema, { ...old, ...input }) as Row;
  const changed = id ? Object.fromEntries(Object.keys(input).filter(key => Object.hasOwn(data, key)).map(key => [key, data[key]])) : data;
  await validateContentImages(c, name, data, changed);
  const timestamp = new Date().toISOString();
  const itemId = id || crypto.randomUUID();
  const keys = Object.keys(changed); // Zod 已移除未知及唯讀欄位；PATCH 僅寫入實際修改欄位。
  const statement = id
    ? c.env.DB.prepare(`UPDATE ${config.table} SET ${[...keys.map(key => `${key} = ?`), 'updated_at = ?'].join(', ')} WHERE id = ?`)
      .bind(...keys.map(key => sqlValue(data[key])), timestamp, itemId)
    : c.env.DB.prepare(`INSERT INTO ${config.table} (${keys.join(', ')}, id, created_at, updated_at) VALUES (${[...keys, 'id', 'created_at', 'updated_at'].map(() => '?').join(', ')})`)
      .bind(...keys.map(key => sqlValue(data[key])), itemId, timestamp, timestamp);
  await c.env.DB.batch([statement, revalidationJob(c.env, [name])]);
  c.executionCtx.waitUntil(flushRevalidation(c.env));
  return c.json(await findItem(c, config.table, itemId), id ? 200 : 201);
}

/** 刪除內容；輪播保留規則由 D1 trigger 同步保護。 */
export async function deleteContent(c: Context<AppEnv>, name: string, id: string): Promise<Response> {
  const { table } = resource(name);
  await findItem(c, table, id);
  await c.env.DB.batch([c.env.DB.prepare(`DELETE FROM ${table} WHERE id = ?`).bind(id), revalidationJob(c.env, [name])]);
  c.executionCtx.waitUntil(flushRevalidation(c.env));
  return new Response(null, { status: 204 });
}

/** 依傳入 ID 順序更新排序；觸發器確保任何不存在的 ID 都使整批回滾。 */
export async function reorderContent(c: Context<AppEnv>, name: string): Promise<Response> {
  const { table } = resource(name);
  const { ids } = validate(reorderSchema, await readJson(c.req.raw));
  // 每筆 INSERT 寫進暫時性驗證表，trigger 會檢查目標 ID 是否存在。
  // 存在性檢查與更新都在同一 batch 中，避免檢查後被刪除的競爭問題。
  const statements = ids.flatMap((id, index) => [
    c.env.DB.prepare('INSERT INTO reorder_checks (resource, item_id) VALUES (?, ?)').bind(name, id),
    c.env.DB.prepare(`UPDATE ${table} SET sort_order = ? WHERE id = ?`).bind(index, id),
  ]);
  try {
    await c.env.DB.batch([...statements, c.env.DB.prepare('DELETE FROM reorder_checks'), revalidationJob(c.env, [name])]);
  } catch (error) {
    if (error instanceof Error && error.message.includes('reorder_not_found')) throw new ApiError(400, 'not_found', '部分項目 ID 不存在，無法完成排序');
    throw error;
  }
  c.executionCtx.waitUntil(flushRevalidation(c.env));
  return listContent(c, name, false);
}

/** 取得首頁品牌文案；資料庫遷移時已建立唯一一筆設定。 */
export async function getHero(c: Context<AppEnv>): Promise<Response> {
  const row = await c.env.DB.prepare('SELECT brand_name, subtitle, updated_at FROM hero_settings WHERE id = 1').first();
  if (!row) throw new Error('Missing hero settings');
  return c.json(row);
}

/** 修改首頁文案，同步排入首頁與輪播快取更新工作。 */
export async function updateHero(c: Context<AppEnv>): Promise<Response> {
  const old = await c.env.DB.prepare('SELECT brand_name, subtitle FROM hero_settings WHERE id = 1').first<Row>();
  const input = await readJson(c.req.raw);
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new ApiError(400, 'validation_error', '請提供物件格式');
  const data = validate(heroSchema, { ...old, ...input });
  await c.env.DB.batch([
    c.env.DB.prepare('UPDATE hero_settings SET brand_name = ?, subtitle = ?, updated_at = ? WHERE id = 1')
      .bind(data.brand_name, data.subtitle, new Date().toISOString()),
    revalidationJob(c.env, ['banner-slides', 'hero-settings']),
  ]);
  c.executionCtx.waitUntil(flushRevalidation(c.env));
  return getHero(c);
}
