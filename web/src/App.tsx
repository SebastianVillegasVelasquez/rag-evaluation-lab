import { AskPage } from './ask/AskPage'
import { Footer } from './components/Footer'
import { Header } from './components/Header'

export function App() {
  return (
    <>
      <Header />
      <main className="wrap">
        <AskPage />
      </main>
      <Footer />
    </>
  )
}
