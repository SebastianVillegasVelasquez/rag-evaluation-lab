import type { AnswerEvent, Fragment } from '../api/ask'

export type Status =
  'empty' | 'searching' | 'answering' | 'answered' | 'no-answer' | 'failed'

/** A question and what is known of its answer so far. */
export type Conversation = {
  status: Status
  question: string
  fragments: Fragment[]
  answer: string
  /** Only when the answer is complete. */
  latencyMs?: number
  configurationId?: string
}

export const EMPTY: Conversation = {
  status: 'empty',
  question: '',
  fragments: [],
  answer: '',
}

export function startConversation(question: string): Conversation {
  return { ...EMPTY, status: 'searching', question }
}

export function applyEvent(
  conversation: Conversation,
  event: AnswerEvent,
): Conversation {
  switch (event.type) {
    case 'fragments':
      return {
        ...conversation,
        status: 'answering',
        fragments: event.fragments,
      }
    case 'text':
      return { ...conversation, answer: conversation.answer + event.text }
    case 'no_answer':
      return { ...conversation, status: 'no-answer' }
    case 'error':
      return { ...conversation, status: 'failed' }
    case 'done':
      return {
        ...conversation,
        status: conversation.status === 'no-answer' ? 'no-answer' : 'answered',
        latencyMs: event.latency_ms,
        configurationId: event.configuration_id,
      }
  }
}

/** Without its last event, the answer was cut on the way. */
export function endConversation(conversation: Conversation): Conversation {
  const isComplete = conversation.latencyMs !== undefined
  return isComplete ? conversation : { ...conversation, status: 'failed' }
}
