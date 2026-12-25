import './LabPage.css'

import { useState } from 'react'

import {
  type Configuration,
  type ContextJudge,
  type Evaluation,
  useConfigurations,
  useEvaluations,
} from '../api/lab'
import { Button } from '../components/Button'
import { ErrorNotice } from '../components/ErrorNotice'
import { PageHeading } from '../components/PageHeading'
import { Section } from '../components/Section'
import { EvaluationForm } from './EvaluationForm'
import { ConfigurationTable } from './ConfigurationTable'
import { ContextJudgePicker } from './ContextJudgePicker'
import {
  areComparable,
  buildRows,
  findHistory,
  findJudgePairs,
  isJudgedBy,
} from './evaluations'
import { formatDate } from '../format'
import { History } from './History'
import { JudgeComparison } from './JudgeComparison'
import { StoppedNotice } from './StoppedNotice'
import { VerdictRules } from './VerdictRules'
import { WorstAnswers } from './WorstAnswers'

export function LabPage() {
  const configurations = useConfigurations()
  const evaluations = useEvaluations()

  if (configurations.data && evaluations.data) {
    return (
      <Results
        configurations={configurations.data}
        evaluations={evaluations.data}
      />
    )
  }
  if (configurations.isError || evaluations.isError) {
    function retry() {
      void configurations.refetch()
      void evaluations.refetch()
    }
    return (
      <>
        <PageHeading title="The scores did not load">
          The evaluations themselves are not affected.
        </PageHeading>
        <ErrorNotice
          title="No response from the server"
          action={<Button onClick={retry}>Retry loading</Button>}
        >
          Check your connection, then try again. This only reads saved results.
        </ErrorNotice>
      </>
    )
  }
  return (
    <PageHeading title="Loading the evaluations">
      <span role="status">Reading the scores of every configuration.</span>
    </PageHeading>
  )
}

type ResultsProps = {
  configurations: Configuration[]
  evaluations: Evaluation[]
}

function Results({
  configurations,
  evaluations: allEvaluations,
}: ResultsProps) {
  const [chosenId, setChosenId] = useState<string>()
  const [chosenJudge, setChosenJudge] = useState<ContextJudge>()

  // Until the visitor chooses, the judge of the last evaluation.
  const judge = chosenJudge ?? allEvaluations[0]?.context_judge ?? 'llm'
  const evaluations = allEvaluations.filter(isJudgedBy(judge))
  const [lastEvaluation] = evaluations
  if (!lastEvaluation) return <NoEvaluations configurations={configurations} />

  const hasBothJudges = evaluations.length < allEvaluations.length
  const judgePairs = findJudgePairs(configurations, allEvaluations)

  const rows = buildRows(configurations, evaluations)
  const finished = rows.flatMap((row) => row.finished ?? [])
  const selected =
    finished.find((item) => item.configuration_id === chosenId) ?? finished[0]
  const passing = finished.filter(({ verdict }) => verdict === 'pass')
  const areAllComparable = finished.every((item) =>
    areComparable(item, finished[0]!),
  )

  return (
    <>
      <PageHeading
        title={`${passing.length} of ${configurations.length} configurations pass`}
      >
        The same questions, asked to every way of cutting the manual. Last
        evaluation: {formatDate(lastEvaluation.created_at)}, judged by{' '}
        {lastEvaluation.llm_model}
        {judge === 'ranges' && ', and the context by ranges'}.
      </PageHeading>
      {hasBothJudges && (
        <ContextJudgePicker
          title="Evaluations with the context judged by"
          selected={judge}
          onChange={setChosenJudge}
        />
      )}

      {rows.map(
        ({ latest }) =>
          latest?.status === 'failed' && (
            <StoppedNotice key={latest.id} evaluation={latest} />
          ),
      )}
      <ConfigurationTable
        rows={rows}
        metrics={lastEvaluation.metrics}
        selectedId={selected?.configuration_id}
        onSelect={setChosenId}
      />
      {!areAllComparable && (
        <p className="lab-warning caption">
          These evaluations did not use the same questions or the same judge, so
          their scores cannot be compared.
        </p>
      )}
      <VerdictRules contextJudge={judge} />

      {selected && (
        <>
          <Section
            title={
              <>
                Scores of <Id evaluation={selected} /> over time
              </>
            }
          >
            <History evaluations={findHistory(selected, evaluations)} />
          </Section>
          <Section
            title={
              <>
                Worst answers of <Id evaluation={selected} />
              </>
            }
          >
            {/* The key starts again from the worst one. */}
            <WorstAnswers key={selected.id} evaluation={selected} />
          </Section>
        </>
      )}
      {judgePairs.length > 0 && (
        <Section title="The two judges of the context, compared">
          <JudgeComparison pairs={judgePairs} />
        </Section>
      )}
      <Section title="New evaluation">
        <EvaluationForm configurations={configurations} />
      </Section>
    </>
  )
}

function Id({ evaluation }: { evaluation: Evaluation }) {
  return <span className="lab-id">{evaluation.configuration_id}</span>
}

function NoEvaluations({
  configurations,
}: {
  configurations: Configuration[]
}) {
  return (
    <>
      <PageHeading title="No evaluations yet">
        Each one scores the answers of a configuration against four thresholds.
      </PageHeading>
      <EvaluationForm configurations={configurations} />
    </>
  )
}
