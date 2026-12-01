import { z } from 'zod';

const envSchema = z.object({
  VITE_API_BASE_URL: z
    .string()
    .refine((val) => val === '' || /^https?:\/\/.+/.test(val), {
      message: 'VITE_API_BASE_URL must be empty (same-origin) or a valid http(s) URL.',
    })
    .default('http://127.0.0.1:8000'),
  VITE_APP_NAME: z.string().min(1).default('AETHER'),
  VITE_APP_ENV: z.enum(['development', 'staging', 'production']).default('development'),
});

export const env = envSchema.parse({
  VITE_API_BASE_URL:
    import.meta.env.VITE_API_BASE_URL !== undefined
      ? import.meta.env.VITE_API_BASE_URL
      : import.meta.env.PROD
        ? ''
        : 'http://127.0.0.1:8000',
  VITE_APP_NAME: import.meta.env.VITE_APP_NAME || undefined,
  VITE_APP_ENV: import.meta.env.VITE_APP_ENV || undefined,
});
