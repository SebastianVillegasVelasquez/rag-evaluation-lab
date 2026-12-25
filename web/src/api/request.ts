export class ApiError extends Error {
  readonly status: number

  constructor(status: number) {
    super(`The API answered with status ${status}`)
    this.status = status
  }
}

type RequestOptions = {
  method?: 'GET' | 'POST'
  body?: unknown
  operatorKey?: string
}

/** Calls the API and reads its answer, which can be empty. */
export async function request<Result>(
  path: string,
  { method = 'GET', body, operatorKey }: RequestOptions = {},
): Promise<Result> {
  const headers = new Headers()
  if (operatorKey) headers.set('Authorization', `Bearer ${operatorKey}`)
  if (body) headers.set('Content-Type', 'application/json')

  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) throw new ApiError(response.status)
  return response.status === 204 ? (undefined as Result) : response.json()
}
