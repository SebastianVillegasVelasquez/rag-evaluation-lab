import './LandingPage.css'

import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { formatDate } from '../format'
import { Architecture } from './Architecture'
import { Decisions } from './Decisions'
import { Journey } from './Journey'
import {
  countQuestions,
  question_count,
  recorded_on,
  results,
} from './recorded'
import { Results } from './Results'
import { Splitter } from './Splitter'

const production = results.find(({ is_production }) => is_production)!

/** Presents the project. Its results are recorded, so it works without the API. */
export function LandingPage() {
  return (
    <>
      <div className="landing-top">
        <h1>It answers questions. Then it grades the answers.</h1>
        <div>
          <p>
            Question answering over the PostgreSQL 19 manual, with a lab that
            compares eight ways of cutting it into fragments.
          </p>
          <p className="landing-actions label">
            <Link className="landing-primary" to="/ask">
              Ask a question
            </Link>
            <Link to="/lab">Open the Lab</Link>
          </p>
        </div>
      </div>
      <Splitter />

      <LandingSection title="One question, step by step">
        <Journey />
      </LandingSection>

      <LandingSection
        title={`Production finds the answer in ${countQuestions(production.kept_after_rerank)} of ${question_count} questions`}
        summary="It has the lowest result of the eight, and that is what the lab is for. Reranking puts the right passage first more often in every configuration."
      >
        <Results />
        <p className="landing-note caption muted">
          Measured on {formatDate(recorded_on)}. Names read strategy, size and
          overlap in characters. The comparison favours long fragments: three of
          4,000 characters contain far more text than three of 256. With{' '}
          {question_count} questions, a small difference means nothing. This
          measures the search: the answers have not been scored with all the
          questions yet.
        </p>
      </LandingSection>

      <LandingSection title="Decisions and what they cost">
        <Decisions />
      </LandingSection>

      <LandingSection title="Test questions take the same path as real ones">
        <Architecture />
      </LandingSection>
    </>
  )
}

type LandingSectionProps = {
  title: string
  summary?: string
  children: ReactNode
}

function LandingSection({ title, summary, children }: LandingSectionProps) {
  return (
    <section className="landing-section">
      <div className="landing-heading">
        <h2>{title}</h2>
        {summary && <p>{summary}</p>}
      </div>
      {children}
    </section>
  )
}
