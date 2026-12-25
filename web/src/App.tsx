import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'

import { AskPage } from './ask/AskPage'
import { Footer } from './components/Footer'
import { Header } from './components/Header'
import { IngestPage } from './ingest/IngestPage'
import { LabPage } from './lab/LabPage'
import { LandingPage } from './landing/LandingPage'
import { OperatorGate } from './operator/OperatorGate'
import { OperatorKeyProvider } from './operator/OperatorKeyProvider'
import { OverviewPage } from './overview/OverviewPage'

const queryClient = new QueryClient({
  // The pages show the error at once, with a button to try again.
  defaultOptions: { queries: { retry: false } },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <OperatorKeyProvider>
        <BrowserRouter>
          <Header />
          <main className="wrap">
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/ask" element={<AskPage />} />
              <Route path="/lab" element={<LabPage />} />
              <Route
                path="/ingest"
                element={
                  <OperatorGate>
                    <IngestPage />
                  </OperatorGate>
                }
              />
              <Route
                path="/overview"
                element={
                  <OperatorGate>
                    <OverviewPage />
                  </OperatorGate>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
          <Footer />
        </BrowserRouter>
      </OperatorKeyProvider>
    </QueryClientProvider>
  )
}
