import './SampleQuestions.css'

const SAMPLES = [
  {
    question:
      'Can a hash index speed up a query with a greater-than condition?',
  },
  { question: 'Can turning off synchronous commit corrupt my database?' },
  {
    question: 'How do I set up replication in MySQL 8?',
    note: 'The manual does not answer this one.',
  },
]

type SampleQuestionsProps = {
  onChoose: (question: string) => void
}

export function SampleQuestions({ onChoose }: SampleQuestionsProps) {
  return (
    <>
      <h2>Try one of these</h2>
      <ul className="samples">
        {SAMPLES.map(({ question, note }) => (
          <li key={question}>
            <button type="button" onClick={() => onChoose(question)}>
              {question}
            </button>
            {note && <p className="caption muted">{note}</p>}
          </li>
        ))}
      </ul>
    </>
  )
}
