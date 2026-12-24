import { z } from 'zod';
import { ApiError } from './errors';

const text = (max?: number) => max ? z.string().trim().max(max) : z.string().trim();
const image = z.object({ image_id: text(128).min(1), image_alt: text(100).default('') });
const serviceImage = image.extend({ title: text(100).default(''), description: text().default('') });
const base = {
  sort_order: z.number().int().min(0).max(2147483647).default(0),
  is_active: z.boolean().default(true),
};

/** 各內容類型共用的欄位規則；預設值只在新增時套用。 */
export const resources = {
  'banner-slides': {
    table: 'banner_slides',
    schema: z.object({
      ...base, title: text(30).min(1), caption: text().default(''),
      image_id: text(128).min(1), image_alt: text(100).default(''), is_active: z.boolean().default(false)
    }),
  },
  about: {
    table: 'about_items',
    schema: z.object({
      ...base, title: text(100).default(''), description: text().default(''),
      type: z.enum(['text', 'image']).default('text'), image_id: text(128).default(''), image_alt: text(100).default('')
    }),
  },
  services: {
    table: 'service_items',
    schema: z.object({
      ...base, name: text(100).min(1), category: z.enum(['powder-brows', 'hairline']).default('powder-brows'), description: text().default(''),
      price: text(50).default(''), url: text(500).default(''), images: z.array(serviceImage).max(100).default([])
    }),
  },
  works: {
    table: 'work_items',
    schema: z.object({
      ...base, title: text(100).min(1), category: z.enum(['眉部設計', '眼部設計', '唇部設計']).default('眉部設計'),
      images: z.array(image).max(100).default([])
    }),
  },
  reviews: {
    table: 'review_items',
    schema: z.object({ ...base, title: text(100).default(''), image_id: text(128).min(1), image_alt: text(100).default('') }),
  },
  faq: { table: 'faq_items', schema: z.object({ ...base, question: text(200).min(1), answer: text().min(1) }) },
} as const;

export type ResourceName = keyof typeof resources;
export const heroSchema = z.object({ brand_name: text(200).min(1), subtitle: text(500).default('') });
export const loginSchema = z.object({ username: text(150).min(1), password: z.string().min(1).max(4096) });
export const reorderSchema = z.object({
  ids: z.array(z.string().uuid()).min(1).max(1000)
    .refine(ids => new Set(ids).size === ids.length, 'ID 不可重複')
});

/** 驗證輸入並把欄位錯誤轉成既有的繁中提示格式。 */
export function validate<S extends z.ZodType>(schema: S, value: unknown): z.output<S> {
  const result = schema.safeParse(value);
  if (result.success) return result.data;
  const fields: Record<string, string[]> = {};
  for (const issue of result.error.issues) {
    const key = issue.path.join('.') || 'non_field_errors';
    (fields[key] ??= []).push(`欄位格式有誤：${issue.message}`);
  }
  throw new ApiError(400, 'validation_error', '輸入資料有誤，請檢查後重試', fields);
}

/** 限制 JSON 請求大小；實際讀取量也計算，不能只相信 Content-Length。 */
export async function readJson(request: Request): Promise<unknown> {
  if (!request.headers.get('content-type')?.toLowerCase().includes('application/json')) {
    throw new ApiError(415, 'unsupported_media_type', '請使用 application/json 格式');
  }
  const reader = request.body?.getReader();
  if (!reader) throw new ApiError(400, 'parse_error', '請提供 JSON 資料');
  const chunks: Uint8Array[] = [];
  let size = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > 1024 * 1024) {
      await reader.cancel();
      throw new ApiError(413, 'payload_too_large', '資料上限為 1 MB，圖片請直接上傳圖片儲存服務');
    }
    chunks.push(value);
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
  try { return JSON.parse(new TextDecoder().decode(bytes)); }
  catch { throw new ApiError(400, 'parse_error', 'JSON 格式不正確'); }
}
