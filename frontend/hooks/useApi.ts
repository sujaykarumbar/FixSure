import { useQuery } from '@tanstack/react-query'
import { api } from '@/services/api'
export function useApi<T>(path: string, auth = true, interval?: number) {
  return useQuery({
    queryKey: [path],
    queryFn: () => api<T>(path, 'GET', undefined, auth),
    refetchInterval: interval,
    enabled: !!path,
  })
}
