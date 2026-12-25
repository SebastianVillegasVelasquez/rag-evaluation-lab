import './Architecture.css'

type Box = { name: string; detail?: string }

const LANES: { name: string; boxes: Box[] }[] = [
  {
    name: 'Index',
    boxes: [
      { name: 'Documents', detail: 'new or modified' },
      { name: 'Split', detail: 'eight configurations' },
      { name: 'Embed', detail: 'local model' },
      { name: 'Store', detail: 'PostgreSQL, pgvector' },
    ],
  },
  {
    name: 'Answer',
    boxes: [
      { name: 'Question', detail: 'from a visitor' },
      { name: 'Search', detail: 'the five closest' },
      { name: 'Rerank', detail: 'keeps the best three' },
      { name: 'Answer', detail: 'with citations' },
    ],
  },
  {
    name: 'Evaluate',
    boxes: [
      { name: 'Test questions', detail: 'with a known answer' },
      { name: 'Same path', detail: 'as a visitor' },
      { name: 'Judge', detail: 'four metrics' },
      { name: 'Verdict', detail: 'against thresholds' },
    ],
  },
]

const STACK = [
  { name: 'API', parts: 'Python, FastAPI, SQLAlchemy' },
  { name: 'Data', parts: 'PostgreSQL with pgvector' },
  {
    name: 'Models',
    parts: 'multilingual-e5-small and bge-reranker-v2-m3, local. Groq answers.',
  },
  { name: 'Evaluation', parts: 'RAGAS' },
  { name: 'Web', parts: 'React, TypeScript, Vite' },
]

/** The three paths through the system, and what it is made of. */
export function Architecture() {
  return (
    <>
      {LANES.map(({ name, boxes }) => (
        <div key={name} className="lane">
          <h3 className="label">{name}</h3>
          <ol>
            {boxes.map((box) => (
              <li key={box.name}>
                {box.name}
                <span className="caption muted">{box.detail}</span>
              </li>
            ))}
          </ol>
        </div>
      ))}
      <dl className="stack">
        {STACK.map(({ name, parts }) => (
          <div key={name}>
            <dt className="label">{name}</dt>
            <dd>{parts}</dd>
          </div>
        ))}
      </dl>
    </>
  )
}
