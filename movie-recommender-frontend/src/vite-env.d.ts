/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Address of the backend, for example http://localhost:8000 */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
