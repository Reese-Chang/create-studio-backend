export interface Env {
  DB: D1Database;
  ENVIRONMENT: string;
  INTERNAL_API_TOKENS: string;
  IMAGE_STORAGE: 'r2' | 'images' | 'mock';
  NEXT_REVALIDATE_URL?: string;
  REVALIDATE_SECRET?: string;
  R2_ACCOUNT_ID?: string;
  R2_ACCESS_KEY_ID?: string;
  R2_SECRET_ACCESS_KEY?: string;
  R2_BUCKET_NAME?: string;
  CLOUDFLARE_ACCOUNT_ID?: string;
  CLOUDFLARE_IMAGES_API_TOKEN?: string;
}

export interface AdminIdentity {
  id: number;
  username: string;
  email: string;
  last_login: string | null;
  session_id: string;
}

export type AppEnv = { Bindings: Env; Variables: { admin: AdminIdentity } };
export type Row = Record<string, unknown>;
