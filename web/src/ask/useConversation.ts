import { useState } from 'react'

import { askQuestion } from '../api/ask'
import {
  applyEvent,
  EMPTY,
  endConversation,
  startConversation,
} from './conversation'

export function useConversation() {
  const [conversation, setConversation] = useState(EMPTY)

  async function ask(question: string) {
    setConversation(startConversation(question))
    try {
      for await (const event of askQuestion(question)) {
        setConversation((current) => applyEvent(current, event))
      }
    } catch (error) {
      console.error(error)
    }
    setConversation(endConversation)
  }

  return { conversation, ask }
}
