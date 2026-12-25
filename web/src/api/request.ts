export class ApiError extends Error {
  readonly status: number

  constructor(status: number) {
    super(`The API answered with status ${status}`)
    this.status = status
  }
}

type RequestOptions = {
  method?: 'GET' | 'POST' | 'DELETE'
  /** A form, or anything that can be sent as JSON. */
  body?: FormData | object
  operatorKey?: string
}

/** Calls the API and reads its answer, which can be empty. */
export async function request<Result>(
  path: string,
  { method = 'GET', body, operatorKey }: RequestOptions = {},
): Promise<Result> {
  const headers = new Headers()
  if (operatorKey) headers.set('Authorization', `Bearer ${operatorKey}`)
  const isJson = body !== undefined && !(body instanceof FormData)
  // The browser adds the type of a form.
  if (isJson) headers.set('Content-Type', 'application/json')

  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    body: isJson ? JSON.stringify(body) : body,
  })
  if (!response.ok) throw new ApiError(response.status)
  return response.status === 204 ? (undefined as Result) : response.json()
}
