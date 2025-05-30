/// <reference types="react" />
/// <reference types="react-dom" />
/// <reference types="next" />

declare namespace NodeJS {
  interface ProcessEnv {
    readonly NODE_ENV: 'development' | 'production' | 'test'
    readonly NEXT_PUBLIC_API_URL: string
  }
} 