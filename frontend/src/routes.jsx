import { Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './components/ProtectedRoute.jsx';
import { AppShell } from './components/AppShell.jsx';
import { RoleGate } from './components/RoleGate.jsx';
import { LoginPage } from './pages/LoginPage.jsx';
import { ChangePasswordPage } from './pages/ChangePasswordPage.jsx';
import { DashboardPage } from './pages/DashboardPage.jsx';
import { AttendancePage } from './pages/AttendancePage.jsx';
import { LeaveBalancePage } from './pages/LeaveBalancePage.jsx';
import { CompanyAttendancePage } from './pages/admin/CompanyAttendancePage.jsx';
import { SettingsPage } from './pages/admin/SettingsPage.jsx';
import { HolidayManagementPage } from './pages/admin/HolidayManagementPage.jsx';
import { MyRequestsPage } from './pages/requests/MyRequestsPage.jsx';
import { PunchRequestPage } from './pages/requests/PunchRequestPage.jsx';
import { LeaveRequestPage } from './pages/requests/LeaveRequestPage.jsx';
import { OvertimeRequestPage } from './pages/requests/OvertimeRequestPage.jsx';
import { ReviewCenterPage } from './pages/review/ReviewCenterPage.jsx';
import { VenueBookingPage } from './pages/VenueBookingPage.jsx';
import { UserManagementPage } from './pages/admin/UserManagementPage.jsx';
import { DepartmentPage } from './pages/admin/DepartmentPage.jsx';
import { SchemaPage } from './pages/admin/SchemaPage.jsx';
import { ExportPage } from './pages/admin/ExportPage.jsx';

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route element={<ProtectedRoute />}>
        <Route path="/change-password" element={<ChangePasswordPage />} />

        <Route element={<AppShell />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/attendance" element={<AttendancePage />} />
          <Route path="/leave-balance" element={<LeaveBalancePage />} />
          <Route path="/requests" element={<MyRequestsPage />} />
          <Route path="/requests/punch/new" element={<PunchRequestPage />} />
          <Route path="/requests/leave/new" element={<LeaveRequestPage />} />
          <Route path="/requests/overtime/new" element={<OvertimeRequestPage />} />
          <Route path="/venue" element={<VenueBookingPage />} />
          <Route
            path="/approvals"
            element={
              <RoleGate roles={['admin', 'manager']}>
                <ReviewCenterPage />
              </RoleGate>
            }
          />
          <Route path="/admin/attendance" element={<CompanyAttendancePage />} />
          <Route path="/admin/settings" element={<SettingsPage />} />
          <Route path="/admin/holidays" element={<HolidayManagementPage />} />
          <Route path="/admin/employees" element={<UserManagementPage />} />
          <Route path="/admin/departments" element={<DepartmentPage />} />
          <Route path="/admin/schema" element={<SchemaPage />} />
          <Route
            path="/admin/exports"
            element={
              <RoleGate roles={['admin', 'manager']}>
                <ExportPage />
              </RoleGate>
            }
          />
        </Route>
      </Route>

      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
