import { useState } from 'react'

import { type Evaluation, useConfigurations, useEvaluations } from '../api/lab'
import { type IndexHealth, useIndexHealth } from '../api/overview'
import { Button } from '../components/Button'
import { ErrorNotice } from '../components/ErrorNotice'
import { PageHeading } from '../components/PageHeading'
import { Section } from '../components/Section'
import { hasFinished } from '../lab/evaluations'
import { IndexHealthTable } from './IndexHealthTable'
import { LastEvaluation } from './LastEvaluation'
import { UsageCharts } from './UsageCharts'

export function OverviewPage() {
  const configurations = useConfigurations()
  const evaluations = useEvaluations()
  const health = useIndexHealth()
  const [days, setDays] = useState(7)

  const queries = [configurations, evaluations, health]
  if (queries.some((query) => query.isError)) {
    return (
      <>
        <PageHeading title="The overview did not load">
          Questions can still be answered.
        </PageHeading>
        <ErrorNotice
          title="No response from the server"
          action={
            <Button
              onClick={() => queries.forEach((query) => void query.refetch())}
            >
              Retry loading
            </Button>
          }
        >
          Check your connection, then try again.
        </ErrorNotice>
      </>
    )
  }
  if (!configurations.data || !evaluations.data || !health.data) {
    return (
      <PageHeading title="Loading the overview">
        <span role="status">Reading the queries and the last checks.</span>
      </PageHeading>
    )
  }

  const production = configurations.data.find((item) => item.is_production)
  const lastEvaluation = evaluations.data.find(
    (item) => item.configuration_id === production?.id && hasFinished(item),
  )
  return (
    <>
      <PageHeading
        title={`${describeVerdict(lastEvaluation)}, ${describeHealth(health.data)}`}
      >
        How the configuration that answers the visitors is doing.
      </PageHeading>
      <UsageCharts days={days} onChange={setDays} />
      <Section title="Last evaluation">
        <LastEvaluation evaluation={lastEvaluation} />
      </Section>
      <Section title="Index health">
        <IndexHealthTable data={health.data} />
      </Section>
    </>
  )
}

function describeVerdict(evaluation?: Evaluation): string {
  switch (evaluation?.verdict) {
    case 'pass':
      return 'Production passes'
    case 'review':
      return 'Production needs a review'
    case 'fail':
      return 'Production fails'
    default:
      return 'Production has no verdict'
  }
}

function describeHealth({ health }: IndexHealth): string {
  if (!health) return 'the index is not checked'
  const problems = health.checks.filter(({ severity }) => severity !== 'ok')
  if (problems.length === 0) return 'the index is in order'
  return problems.length === 1
    ? '1 index check needs attention'
    : `${problems.length} index checks need attention`
}
