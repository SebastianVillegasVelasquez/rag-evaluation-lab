import './Decisions.css'

type Decision = { title: string; problem: string; choice: string; cost: string }

const DECISIONS: Decision[] = [
  {
    title: 'Look for the evidence, not for a fragment',
    problem:
      'Every configuration makes different fragments, so a list of the right ones is only valid for one of them.',
    choice:
      'Each test question has an exact quote of the manual. A fragment is right if it contains at least half of it.',
    cost: 'The quotes were chosen by hand, and must appear only once in their document.',
  },
  {
    title: 'Rerank after searching',
    problem:
      'The search finds passages about the topic, and not always the one with the answer.',
    choice:
      'A second model reads the question with each candidate, and sorts them again.',
    cost: 'It takes memory, and every question waits for it.',
  },
  {
    title: 'Index only what changed',
    problem: 'Embedding the whole manual to update one page is a waste.',
    choice:
      'Each document is cut and compared with what is stored. If it is the same, it is skipped.',
    cost: 'Another way of cutting, or another model, still means indexing everything.',
  },
  {
    title: 'Cite fragments, not pages',
    problem:
      'A link to a long page does not let anyone check a single sentence.',
    choice:
      'Each sentence points to the fragment that supports it, next to the answer.',
    cost: 'A short fragment can be hard to understand without the rest of its page.',
  },
  {
    title: 'Do not store the questions',
    problem: 'People write private things in a text box.',
    choice:
      'Only the date, the latency, the number of fragments and the outcome are stored.',
    cost: 'The real questions cannot be used to improve the answers.',
  },
]

/** What was decided, why, and what it costs. */
export function Decisions() {
  return DECISIONS.map(({ title, problem, choice, cost }) => (
    <div key={title} className="decision">
      <h3>{title}</h3>
      <dl>
        <div>
          <dt className="label">Problem</dt>
          <dd>{problem}</dd>
        </div>
        <div>
          <dt className="label">Choice</dt>
          <dd>{choice}</dd>
        </div>
        <div>
          <dt className="label">Cost</dt>
          <dd>{cost}</dd>
        </div>
      </dl>
    </div>
  ))
}
