import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import ProtectedRoute from './components/ProtectedRoute';
import AnalyticsIndexPage from './pages/AnalyticsIndexPage';
import BattlePage from './pages/BattlePage';
import CreateSurveyPage from './pages/CreateSurveyPage';
import DashboardPage from './pages/DashboardPage';
import DecisionPassportPage from './pages/DecisionPassportPage';
import ExplorePage from './pages/ExplorePage';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import MySurveysPage from './pages/MySurveysPage';
import ProfilePage from './pages/ProfilePage';
import RegisterPage from './pages/RegisterPage';
import ResultsPage from './pages/ResultsPage';
import VotePage from './pages/VotePage';

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/explore" element={<ExplorePage />} />

      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <DashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/create"
        element={
          <ProtectedRoute>
            <CreateSurveyPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/my-surveys"
        element={
          <ProtectedRoute>
            <MySurveysPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analytics"
        element={
          <ProtectedRoute>
            <AnalyticsIndexPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <ProfilePage />
          </ProtectedRoute>
        }
      />

      <Route path="/surveys/:id/vote" element={<VotePage />} />
      <Route path="/surveys/:id/results" element={<ResultsPage />} />
      <Route path="/surveys/:id/battle" element={<BattlePage />} />
      <Route path="/surveys/:id/decision-passport" element={<DecisionPassportPage />} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
