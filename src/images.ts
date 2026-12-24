import { AwsClient } from 'aws4fetch';
import type { Env } from './types';
import { ApiError } from './errors';

/** 檢查圖片服務設定；正式環境缺少設定時回報錯誤，不產生假上傳網址。 */
function storageMode(env: Env): string {
  if (env.IMAGE_STORAGE === 'mock' && env.ENVIRONMENT !== 'production') return 'mock';
  if (env.IMAGE_STORAGE === 'r2' && env.R2_ACCOUNT_ID && env.R2_ACCESS_KEY_ID && env.R2_SECRET_ACCESS_KEY && env.R2_BUCKET_NAME) return 'r2';
  if (env.IMAGE_STORAGE === 'images' && env.CLOUDFLARE_ACCOUNT_ID && env.CLOUDFLARE_IMAGES_API_TOKEN) return 'images';
  throw new ApiError(502, 'cloudflare_service_error', '圖片服務尚未正確設定');
}

/** 建立 R2 簽章客戶端，金鑰僅在 Worker 內使用。 */
function r2Client(env: Env): AwsClient {
  return new AwsClient({ accessKeyId: env.R2_ACCESS_KEY_ID!, secretAccessKey: env.R2_SECRET_ACCESS_KEY!, service: 's3', region: 'auto' });
}

/** 組合固定帳戶與 bucket 的 R2 網址，不使用使用者提供的主機。 */
function r2Url(env: Env, id: string): string {
  return `https://${env.R2_ACCOUNT_ID}.r2.cloudflarestorage.com/${encodeURIComponent(env.R2_BUCKET_NAME!)}/${encodeURIComponent(id)}`;
}

/** 向 Cloudflare Images 送出有逾時限制的請求。 */
async function imagesRequest(env: Env, path: string, init?: RequestInit): Promise<Response> {
  return fetch(`https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/images/${path}`, {
    ...init, headers: { ...init?.headers, Authorization: `Bearer ${env.CLOUDFLARE_IMAGES_API_TOKEN}` }, signal: AbortSignal.timeout(10000),
  });
}

/** 產生 30 分鐘內有效的直接上傳連結；支援圖片（img_）與影片（vid_）。 */
export async function generateUploadUrl(
  env: Env,
  mediaType: 'image' | 'video' = 'image',
): Promise<{ upload_url: string; image_id: string }> {
  const mode = storageMode(env);
  const isVideo = mediaType === 'video';
  if (mode === 'mock') {
    const id = `${isVideo ? 'mock-vid-' : 'mock-img-'}${crypto.randomUUID()}`;
    return { upload_url: `https://upload.imagedelivery.net/mock-upload/${id}`, image_id: id };
  }
  if (isVideo && mode !== 'r2') {
    throw new ApiError(502, 'cloudflare_service_error', '影片上傳功能僅支援 Cloudflare R2 儲存空間');
  }
  try {
    if (mode === 'r2') {
      const prefix = isVideo ? 'vid_' : 'img_';
      const id = `${prefix}${crypto.randomUUID().replaceAll('-', '')}`;
      const url = new URL(r2Url(env, id));
      url.searchParams.set('X-Amz-Expires', '1800');
      const request = await r2Client(env).sign(url.toString(), { method: 'PUT', aws: { signQuery: true } });
      return { upload_url: request.url, image_id: id };
    }
    const body = new FormData();
    body.set('expiry', new Date(Date.now() + 1800000).toISOString());
    body.set('metadata', JSON.stringify({ purpose: 'create-studio-cms' }));
    const response = await imagesRequest(env, 'v2/direct_upload', { method: 'POST', body });
    const data = await response.json() as { success: boolean; result?: { uploadURL: string; id: string } };
    if (!response.ok || !data.success || !data.result) throw new Error('Upload service error');
    return { upload_url: data.result.uploadURL, image_id: data.result.id };
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(502, 'cloudflare_service_error', '無法取得上傳連結，請稍後再試');
  }
}

/** 儲存圖片 ID 前確認檔案存在；既有網址／本機路徑僅作內容儲存，不向外抓取。 */
export async function verifyImage(env: Env, id: string): Promise<void> {
  if (/^https?:\/\//.test(id) || (id.startsWith('/') && !id.startsWith('//'))) return;
  const mode = storageMode(env);
  if (mode === 'mock') return;
  try {
    let response: Response;
    if (mode === 'r2') {
      const request = await r2Client(env).sign(r2Url(env, id), { method: 'HEAD' });
      response = await fetch(request, { signal: AbortSignal.timeout(5000) });
      await response.body?.cancel();
    } else {
      response = await imagesRequest(env, `v1/${encodeURIComponent(id)}`);
      if (response.ok) {
        const data = await response.json() as { success: boolean; result?: { draft?: boolean } };
        if (!data.success) throw new Error('Image service error');
        if (data.result?.draft) throw new ApiError(400, 'validation_error', '圖片尚未完成上傳', { image_id: ['請完成上傳後再儲存'] });
      }
    }
    if (response.status === 404) throw new ApiError(400, 'validation_error', '找不到指定的圖片', { image_id: ['請重新上傳圖片'] });
    if (!response.ok) throw new Error('Image service error');
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(502, 'cloudflare_service_error', '圖片驗證服務暫時無法連線');
  }
}
