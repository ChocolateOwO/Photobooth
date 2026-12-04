import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'

import { createAdminApiClient, type AdminApiClient } from '../shared/api/adminClient'
import { AdminApiProvider } from '../shared/api/AdminApiContext'
import { ApiClientProvider } from '../shared/api/ApiClientContext'
import type { ApiClient } from '../shared/api/client'

const unpairedKeys = { get: () => null, set: () => undefined, clear: () => undefined }

export function App({
  apiClient,
  adminClient,
  children,
}: {
  apiClient?: ApiClient
  adminClient?: AdminApiClient
  children: ReactNode
}) {
  const [queryClient] = useState(() => new QueryClient())
  const [admin] = useState<AdminApiClient>(
    () => adminClient ?? createAdminApiClient(undefined, unpairedKeys),
  )
  return (
    <QueryClientProvider client={queryClient}>
      <ApiClientProvider {...(apiClient ? { client: apiClient } : {})}>
        <AdminApiProvider client={admin}>
          {children}
        </AdminApiProvider>
      </ApiClientProvider>
    </QueryClientProvider>
  )
}