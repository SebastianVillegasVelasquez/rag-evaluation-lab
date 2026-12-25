import type { components } from './schema'

export type AnswerEvent = components['schemas']['AnswerEvent']
export type Fragment = components['schemas']['Fragment']

/** Asks a question and yields what the API sends, as soon as it arrives. */
export async function* askQuestion(
  question: string,
): AsyncGenerator<AnswerEvent> {
  const response = await fetch('/api/v1/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
  if (!response.ok || !response.body) {
    throw new Error(`The API answered with status ${response.status}`)
  }
  for await (const line of readLines(response.body)) {
    yield JSON.parse(line) as AnswerEvent
  }
}

/** The network can cut a line anywhere, even in the middle of a character. */
export async function* readLines(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<string> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let pending = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    pending += decoder.decode(value, { stream: true })
    const lines = pending.split('\n')
    pending = lines.pop() ?? ''
    yield* lines.filter((line) => line.trim())
  }
  if (pending.trim()) yield pending
}
