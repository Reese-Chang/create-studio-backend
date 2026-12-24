import type { Context } from 'hono';
import type { AppEnv } from './types';

/** 可預期的錯誤：保留 HTTP 狀態、代碼與欄位提示。 */
export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string,
    public fields: Record<string, string[]> = {}, public retryAfter?: number) {
    super(message);
  }
}

/** 將例外轉成前端既有的錯誤格式，不洩漏 SQL 或金鑰。 */
export function errorResponse(error: Error, c: Context<AppEnv>): Response {
  if (error instanceof ApiError) {
    const headers = error.retryAfter ? { 'Retry-After': String(error.retryAfter) } : undefined;
    return Response.json({ error_code: error.code, message: error.message, fields: error.fields },
      { status: error.status, headers });
  }
  // D1 trigger 在資料庫內保護輪播數量，並避免同時寫入時破壞規則。
  if (error.message.includes('last_active_slide')) {
    return Response.json({ error_code: 'last_active_slide', message: '至少需保留一張啟用中的輪播圖',
      fields: { is_active: ['無法停用或刪除最後一張啟用中的輪播圖'] } }, { status: 400 });
  }
  if (error.message.includes('max_active_slides')) {
    return Response.json({ error_code: 'validation_error', message: '啟用中的輪播圖上限為 6 張',
      fields: { is_active: ['啟用中的輪播圖上限為 6 張'] } }, { status: 400 });
  }
  // Workers 的密碼運算限制會拋出 NotSupportedError；僅在伺服器日誌記錄
  // 此類執行環境錯誤的原因，不記錄請求內容、金鑰或一般 SQL 錯誤細節。
  if (error.name === 'NotSupportedError') {
    console.error('Unhandled backend error', error.name, error.message.slice(0, 1000));
  } else {
    console.error('Unhandled backend error', error.name);
  }
  return c.json({ error_code: 'internal_server_error', message: '伺服器內部錯誤，請稍後再試', fields: {} }, 500);
}
