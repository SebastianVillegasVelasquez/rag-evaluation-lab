import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'

import { AskPage } from './ask/AskPage'
import { Footer } from './components/Footer'
import { Header } from './components/Header'
import { LabPage } from './lab/LabPage'

const queryClient = new QueryClient({
  // The pages show the error at once, with a button to try again.
  defaultOptions: { queries: { retry: false } },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Header />
        <main className="wrap">
          <Routes>
            <Route path="/ask" element={<AskPage />} />
            <Route path="/lab" element={<LabPage />} />
            <Route path="*" element={<Navigate to="/ask" replace />} />
          </Routes>
        </main>
        <Footer />
      </BrowserRouter>
    </QueryClientProvider>
  )
}
