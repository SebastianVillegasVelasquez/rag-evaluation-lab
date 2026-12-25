import './AskPage.css'

import { useState } from 'react'

import { AnswerPanel } from './AnswerPanel'
import { FragmentList } from './FragmentList'
import { QuestionForm } from './QuestionForm'
import { SampleQuestions } from './SampleQuestions'
import { useConversation } from './useConversation'

export function AskPage() {
  const [question, setQuestion] = useState('')
  const [selectedId, setSelectedId] = useState<string>()
  const { conversation, ask } = useConversation()

  const { status, fragments } = conversation
  const isBusy = status === 'searching' || status === 'answering'
  const hasFragments = fragments.length > 0 && status !== 'failed'

  function start(newQuestion: string) {
    setQuestion(newQuestion)
    setSelectedId(undefined)
    void ask(newQuestion)
  }

  function showFragment(id: string) {
    setSelectedId(id)
    document.getElementById(id)?.scrollIntoView({ block: 'nearest' })
  }

  return (
    <>
      <div className="ask-heading">
        <h1>Ask the PostgreSQL 19 manual</h1>
        <p className="muted">
          Every answer cites the fragments it came from. If the manual has no
          answer, it says so.
        </p>
      </div>

      <QuestionForm
        question={question}
        isBusy={isBusy}
        onChange={setQuestion}
        onAsk={start}
      />

      <div className={hasFragments ? 'ask-result ask-columns' : 'ask-result'}>
        <section aria-label="Answer">
          {status === 'empty' ? (
            <SampleQuestions onChoose={start} />
          ) : (
            <AnswerPanel
              conversation={conversation}
              onCite={showFragment}
              onRetry={() => start(conversation.question)}
            />
          )}
        </section>
        {hasFragments && (
          <FragmentList conversation={conversation} selectedId={selectedId} />
        )}
      </div>
    </>
  )
}
