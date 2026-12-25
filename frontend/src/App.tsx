import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { api } from './api/client'
import { tr } from './i18n'
import { AppLayout } from './components/AppLayout'
import { ProtectedRoute } from './components/ProtectedRoute'

// Mọi trang nạp lười (sau đăng ký, 2026-12-20): gói chính từ 631 kB xuống còn phần khung (layout, điều hướng, API);
// mỗi trang là một chunk riêng, chỉ tải khi mở. React/React Router nằm ở chunk "vendor" (vite.config.ts).
const AccountDeletePage = lazy(() => import('./pages/AccountDeletePage').then((m) => ({ default: m.AccountDeletePage })))
const BuddyPickerPage = lazy(() => import('./pages/BuddyPickerPage').then((m) => ({ default: m.BuddyPickerPage })))
const ChatPage = lazy(() => import('./pages/ChatPage').then((m) => ({ default: m.ChatPage })))
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })))
const ErrorsPage = lazy(() => import('./pages/ErrorsPage').then((m) => ({ default: m.ErrorsPage })))
const ExplorePage = lazy(() => import('./pages/ExplorePage').then((m) => ({ default: m.ExplorePage })))
const LearnEntry = lazy(() => import('./pages/LearnEntry').then((m) => ({ default: m.LearnEntry })))
const LessonPage = lazy(() => import('./pages/LessonPage').then((m) => ({ default: m.LessonPage })))
const PacksListPage = lazy(() => import('./pages/PacksPage').then((m) => ({ default: m.PacksListPage })))
const PackDetailPage = lazy(() => import('./pages/PacksPage').then((m) => ({ default: m.PackDetailPage })))
const PackPrintPage = lazy(() => import('./pages/PacksPage').then((m) => ({ default: m.PackPrintPage })))
const PlacementPage = lazy(() => import('./pages/PlacementPage').then((m) => ({ default: m.PlacementPage })))
const PracticeSetPage = lazy(() => import('./pages/PracticeSetPage').then((m) => ({ default: m.PracticeSetPage })))
const PrivacyPage = lazy(() => import('./pages/PrivacyPage').then((m) => ({ default: m.PrivacyPage })))
const ProfilePage = lazy(() => import('./pages/ProfilePage').then((m) => ({ default: m.ProfilePage })))
const ReviewSessionPage = lazy(() => import('./pages/ReviewSessionPage').then((m) => ({ default: m.ReviewSessionPage })))
const ReviewPage = lazy(() => import('./pages/ReviewPage').then((m) => ({ default: m.ReviewPage })))
const WelcomePage = lazy(() => import('./pages/WelcomePage').then((m) => ({ default: m.WelcomePage })))
// Tách chunk riêng cho trang đăng nhập/đăng ký để đo dung lượng và tải nhanh khi chưa đăng nhập.
const AuthPage = lazy(() => import('./pages/AuthPage').then((m) => ({ default: m.AuthPage })))
// Tuần 13 (sau đăng ký): Giáo viên ảo tách chunk riêng, chỉ tải khi mở /teacher.
const ExamsPage = lazy(() => import('./pages/ExamsPage').then((m) => ({ default: m.ExamsPage })))
const ExamAttemptPage = lazy(() => import('./pages/ExamAttemptPage').then((m) => ({ default: m.ExamAttemptPage })))
// Trang Từ vựng tách chunk riêng.
const VocabPage = lazy(() => import('./pages/VocabPage').then((m) => ({ default: m.VocabPage })))
const VocabSetPage = lazy(() => import('./pages/VocabSetPage').then((m) => ({ default: m.VocabSetPage })))
const VocabStudyPage = lazy(() => import('./pages/VocabStudyPage').then((m) => ({ default: m.VocabStudyPage })))
const TeacherPage = lazy(() => import('./pages/TeacherPage').then((m) => ({ default: m.TeacherPage })))

function PageLoading() {
  return <p role="status" aria-live="polite" className="p-6 text-center opacity-70">{tr('Đang tải…')}</p>
}

export default function App() {
  return <AppLayout><Suspense fallback={<PageLoading />}><Routes>
    <Route path="/" element={<Navigate to={api.hasToken ? '/learn' : '/login'} replace />} />
    <Route path="/login" element={<Suspense fallback={null}><AuthPage defaultMode="login" /></Suspense>} />
    <Route path="/register" element={<Suspense fallback={null}><AuthPage defaultMode="register" /></Suspense>} />
    <Route path="/privacy" element={<PrivacyPage />} />
    <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
    <Route path="/welcome" element={<ProtectedRoute><WelcomePage /></ProtectedRoute>} />
    <Route path="/buddy" element={<ProtectedRoute><BuddyPickerPage /></ProtectedRoute>} />
    <Route path="/chat" element={<ProtectedRoute><ChatPage /></ProtectedRoute>} />
    <Route path="/placement" element={<ProtectedRoute><PlacementPage /></ProtectedRoute>} />
    <Route path="/learn" element={<ProtectedRoute><LearnEntry /></ProtectedRoute>} />
    <Route path="/lesson" element={<ProtectedRoute><LessonPage /></ProtectedRoute>} />
    <Route path="/explore" element={<ProtectedRoute><ExplorePage /></ProtectedRoute>} />
    <Route path="/practice" element={<ProtectedRoute><PracticeSetPage /></ProtectedRoute>} />
    <Route path="/review/session" element={<ProtectedRoute><ReviewSessionPage /></ProtectedRoute>} />
    <Route path="/review" element={<ProtectedRoute><ReviewPage /></ProtectedRoute>} />
    <Route path="/vocab" element={<ProtectedRoute><Suspense fallback={null}><VocabPage /></Suspense></ProtectedRoute>} />
    <Route path="/vocab/study" element={<ProtectedRoute><Suspense fallback={null}><VocabStudyPage /></Suspense></ProtectedRoute>} />
    <Route path="/vocab/sets/:setId" element={<ProtectedRoute><Suspense fallback={null}><VocabSetPage /></Suspense></ProtectedRoute>} />
    <Route path="/exams" element={<ProtectedRoute><Suspense fallback={null}><ExamsPage /></Suspense></ProtectedRoute>} />
    <Route path="/exams/:attemptId" element={<ProtectedRoute><Suspense fallback={null}><ExamAttemptPage /></Suspense></ProtectedRoute>} />
    <Route path="/packs" element={<ProtectedRoute><PacksListPage /></ProtectedRoute>} />
    <Route path="/packs/:packId" element={<ProtectedRoute><PackDetailPage /></ProtectedRoute>} />
    <Route path="/packs/:packId/print" element={<ProtectedRoute><PackPrintPage /></ProtectedRoute>} />
    <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
    <Route path="/errors" element={<ProtectedRoute><ErrorsPage /></ProtectedRoute>} />
    <Route path="/teacher" element={<ProtectedRoute><Suspense fallback={null}><TeacherPage /></Suspense></ProtectedRoute>} />
    <Route path="/account/delete" element={<ProtectedRoute><AccountDeletePage /></ProtectedRoute>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></Suspense></AppLayout>
}
