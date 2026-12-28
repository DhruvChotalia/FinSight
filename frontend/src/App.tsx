import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import { Header } from '@/components/layout/Header'
import Dashboard from '@/pages/Dashboard'
import Search from '@/pages/Search'
import AskAI from '@/pages/AskAI'
import Alerts from '@/pages/Alerts'
import CompanyDetail from '@/pages/CompanyDetail'

export default function App() {
  return (
    <BrowserRouter>
      <div className="flex h-screen overflow-hidden bg-surface-base">
        <Sidebar />
        <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
          <Header />
          <main className="flex-1 flex flex-col overflow-hidden">
            <Routes>
              <Route path="/"              element={<Dashboard />} />
              <Route path="/search"        element={<Search />} />
              <Route path="/ask"           element={<AskAI />} />
              <Route path="/alerts"        element={<Alerts />} />
              <Route path="/company/:ticker" element={<CompanyDetail />} />
              <Route path="*"              element={<Navigate to="/" replace />} />
            </Routes>
          </main>
        </div>
      </div>
    </BrowserRouter>
  )
}
