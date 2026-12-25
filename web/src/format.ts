const DATE = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium' })

export function formatDate(date: string): string {
  return DATE.format(new Date(date))
}
