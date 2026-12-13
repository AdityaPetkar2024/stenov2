import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import LanguageModal from './components/LanguageModal'
import { getSession } from './lib/session'
import CitizenWorkspace from './pages/CitizenWorkspace'
import HomePage from './pages/HomePage'
import LoginPage from './pages/LoginPage'
import OfficerDashboard from './pages/OfficerDashboard'
import Directory from './pages/citizen/Directory'
import Documents from './pages/citizen/Documents'
import Grievances from './pages/citizen/Grievances'
import Help from './pages/citizen/Help'
import Notifications from './pages/citizen/Notifications'

function CitizenGate({ page = <CitizenWorkspace /> }: { page?: ReactNode }) {
  return getSession('citizen') ? page : <Navigate to="/login?as=citizen" replace />
}
function OfficerGate() {
  return getSession('officer') ? <OfficerDashboard /> : <LoginPage initial="officer" />
}

export default function App() {
  return (
    <BrowserRouter>
      <LanguageModal />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/app" element={<CitizenGate />} />
        <Route path="/app/grievances" element={<CitizenGate page={<Grievances />} />} />
        <Route path="/app/documents" element={<CitizenGate page={<Documents />} />} />
        <Route path="/app/directory" element={<CitizenGate page={<Directory />} />} />
        <Route path="/app/notifications" element={<CitizenGate page={<Notifications />} />} />
        <Route path="/app/help" element={<CitizenGate page={<Help />} />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/admin" element={<OfficerGate />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
