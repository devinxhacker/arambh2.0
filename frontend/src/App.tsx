import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useAuthStore } from './store/authStore'
import ChatPage from './pages/ChatPage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import AdminPage from './pages/AdminPage'
import LandingPage from './pages/LandingPage'
import CollegesPage from './pages/CollegesPage'
import AdminDashboardPage from './pages/AdminDashboardPage'
import AdminUsersPage from './pages/AdminUsersPage'
import AdminCollegesPage from './pages/AdminCollegesPage'
import AdminCollegeAdminRequestsPage from './pages/AdminCollegeAdminRequestsPage'
import AdminApprovalQueuePage from './pages/AdminApprovalQueuePage'
import CollegeAdminDashboardPage from './pages/CollegeAdminDashboardPage'
import CollegeAdminUploadPage from './pages/CollegeAdminUploadPage'
import CollegeAdminSubmissionsPage from './pages/CollegeAdminSubmissionsPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 5 * 60 * 1000 } }
})

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuthStore()
  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />
}

function AdminRoute({ children }: { children: React.ReactNode }) {
  const { user, isAuthenticated } = useAuthStore()
  if (!isAuthenticated) return <Navigate to="/login" replace />
  if (user?.role !== 'admin' && user?.role !== 'superadmin') return <Navigate to="/chat" replace />
  return <>{children}</>
}

function CollegeAdminRoute({ children }: { children: React.ReactNode }) {
  const { user, isAuthenticated } = useAuthStore()
  if (!isAuthenticated) return <Navigate to="/login" replace />
  if (user?.role !== 'college_admin') return <Navigate to="/chat" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/colleges" element={<CollegesPage />} />
          <Route path="/chat" element={<ProtectedRoute><ChatPage /></ProtectedRoute>} />
          <Route path="/admin" element={<AdminRoute><AdminPage /></AdminRoute>} />
          
          {/* Admin Portal Routes */}
          <Route path="/admin/dashboard" element={<AdminRoute><AdminDashboardPage /></AdminRoute>} />
          <Route path="/admin/users" element={<AdminRoute><AdminUsersPage /></AdminRoute>} />
          <Route path="/admin/colleges" element={<AdminRoute><AdminCollegesPage /></AdminRoute>} />
          <Route path="/admin/college-admin-requests" element={<AdminRoute><AdminCollegeAdminRequestsPage /></AdminRoute>} />
          <Route path="/admin/approval-queue" element={<AdminRoute><AdminApprovalQueuePage /></AdminRoute>} />
          
          {/* College Admin Portal Routes */}
          <Route path="/college-admin/dashboard" element={<CollegeAdminRoute><CollegeAdminDashboardPage /></CollegeAdminRoute>} />
          <Route path="/college-admin/upload" element={<CollegeAdminRoute><CollegeAdminUploadPage /></CollegeAdminRoute>} />
          <Route path="/college-admin/submissions" element={<CollegeAdminRoute><CollegeAdminSubmissionsPage /></CollegeAdminRoute>} />
          
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
