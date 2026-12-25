import { ApiError, request } from '../api/request'
import { useOperatorKey } from './operatorKey'

/** Calls the API as the operator, whose key is asked again if it is rejected. */
export function useOperatorRequest(): typeof request {
  const { key, setKey } = useOperatorKey()
  return async (path, options) => {
    try {
      return await request(path, { ...options, operatorKey: key })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) setKey(undefined)
      throw error
    }
  }
}
