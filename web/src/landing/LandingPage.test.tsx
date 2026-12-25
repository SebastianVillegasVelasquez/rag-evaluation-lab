import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'

import { LandingPage } from './LandingPage'
import { journey, results } from './recorded'

beforeEach(() => {
  render(
    <MemoryRouter>
      <LandingPage />
    </MemoryRouter>,
  )
})

it('cuts the paragraph again when the size changes', () => {
  expect(screen.getByText('4 fragments')).toBeVisible()
  fireEvent.change(screen.getByLabelText('Fragment size'), {
    target: { value: '300' },
  })
  expect(screen.getByText('2 fragments')).toBeVisible()
})

it('follows a question to its answer', async () => {
  await userEvent.click(screen.getByRole('button', { name: /Search/ }))
  expect(screen.getAllByText(/^similarity/)).toHaveLength(
    journey.fragments.length,
  )
  await userEvent.click(screen.getByRole('button', { name: /Answer/ }))
  expect(screen.getByText(journey.answer)).toBeVisible()
})

it('shows the recorded results, the best configuration first', () => {
  const [, first, ...others] = within(screen.getByRole('table')).getAllByRole(
    'row',
  )
  expect(others).toHaveLength(results.length - 1)
  expect(first).toHaveTextContent('recursive-4000-200')
})
