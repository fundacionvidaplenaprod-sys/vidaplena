import { Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext'; // ✅ 1. IMPORTA ESTO (Ajusta la ruta si es diferente)

import LoginPage from './pages/auth/LoginPage';
import DashboardLayout from './components/layout/DashboardLayout';
import PatientsListPage from './pages/patients/PatientsListPage';
import RegisterPatientPage from './pages/patients/RegisterPatientPage';
import PatientDetailsPage from './pages/patients/PatientDetailsPage';
import MyDocumentsPage from './pages/patients/MyDocumentsPage';
import SelfRegisterPatientPage from './pages/patients/SelfRegisterPatientPage';
import RegistroCerradoPage from './pages/patients/RegistroCerradoPage';
import { AUTOREGISTRO_HABILITADO } from './constants/features';
import PatientReviewPage from './pages/admin/PatientReviewPage';
import UsersManagementPage from './pages/admin/UsersManagementPage';
import ContributionsReviewPage from './pages/admin/ContributionsReviewPage';
import DashboardHome from './pages/dashboard/DashboardHome';
import DonationsWarehousePage from './pages/warehouse/DonationsWarehousePage';
import ReportsPage from './pages/reports/ReportsPage';
import LandingPage from './pages/LandingPage';
import AppEntry from './pages/AppEntry';
import OfflineNotice from './components/pwa/OfflineNotice';
import SoloEnElNavegador from './components/pwa/SoloEnElNavegador';
import { isStandalone } from './utils/appMode';
import DirectorDeliveryPage from './pages/director/DirectorDeliveryPage';
import AppointmentBookingPage from './pages/appointments/AppointmentBookingPage';
import DoctorAgendaPage from './pages/admin/DoctorAgendaPage';
import BeneficiaryNamesPage from './pages/admin/BeneficiaryNamesPage';
import GalleryManagementPage from './pages/admin/GalleryManagementPage';
import PaymentQrManagementPage from './pages/admin/PaymentQrManagementPage';
import ContactInfoManagementPage from './pages/admin/ContactInfoManagementPage';
import SocialEvaluationsReviewPage from './pages/admin/SocialEvaluationsReviewPage';
import SocialEvaluationSelfPage from './pages/patients/SocialEvaluationSelfPage';
import DepartmentalDashboardPage from './pages/departmental/DepartmentalDashboardPage';
import AssistedRegistrationPage from './pages/assisted/AssistedRegistrationPage';
import AssistedRegistrationDetailPage from './pages/assisted/AssistedRegistrationDetailPage';
import AssistedReportPage from './pages/assisted/AssistedReportPage';

function App() {
  return (
    // ✅ 2. ENVUELVE TODO EL CONTENIDO CON AUTHPROVIDER
    <AuthProvider>
      <OfflineNotice />
      <Routes>
        {/* 1. Landing, Login y Redirección Inicial */}
        {/* Abierta desde el ícono del teléfono, la app entra por /app (portal o login), nunca por la página pública. */}
        <Route path="/" element={isStandalone() ? <Navigate to="/app" replace /> : <LandingPage />} />
        <Route path="/app" element={<AppEntry />} />
        <Route path="/login" element={<LoginPage />} />

        {/* 2. ZONA ADMIN (El Dashboard). Solo en el navegador: la app del teléfono es solo para beneficiarios. */}
        <Route path="/dashboard" element={<SoloEnElNavegador><DashboardLayout /></SoloEnElNavegador>}>
          {/* El Portero (index) decide a dónde vas */}
          <Route index element={<DashboardHome />} />

          {/* Rutas exclusivas de Admin */}
          <Route path="lista-pacientes" element={<PatientsListPage />} />
          <Route path="registro-paciente" element={<RegisterPatientPage />} />
          <Route path="editar-paciente/:id" element={<RegisterPatientPage />} />
          <Route path="pacientes/:id" element={<PatientDetailsPage />} />
          <Route path="pacientes/:id/review" element={<PatientReviewPage />} />
          <Route path="usuarios" element={<UsersManagementPage />} />
          <Route path="revision-aportes" element={<ContributionsReviewPage />} />
          <Route path="almacen-donaciones" element={<DonationsWarehousePage />} />
          <Route path="reportes" element={<ReportsPage />} />
          <Route path="agenda-medica" element={<DoctorAgendaPage />} />
          <Route path="corregir-beneficiarios" element={<BeneficiaryNamesPage />} />
          <Route path="galeria" element={<GalleryManagementPage />} />
          <Route path="qr-pagos" element={<PaymentQrManagementPage />} />
          <Route path="contacto" element={<ContactInfoManagementPage />} />
          <Route path="evaluacion-social" element={<SocialEvaluationsReviewPage />} />
          <Route path="panel-departamental" element={<DepartmentalDashboardPage />} />
          <Route path="registro-asistido" element={<AssistedRegistrationPage />} />
          <Route path="registro-asistido/reporte" element={<AssistedReportPage />} />
          <Route path="registro-asistido/:id" element={<AssistedRegistrationDetailPage />} />
        </Route>

        {/* 3. ZONA PACIENTE (Totalmente separada) */}
        {/* IMPORTANTE: Esta ruta NO está dentro de dashboard */}
        <Route path="/mi-portal" element={<MyDocumentsPage />} />
        <Route path="/mi-evaluacion-social" element={<SocialEvaluationSelfPage />} />
        {/* Registro público: mientras AUTOREGISTRO_HABILITADO sea false (constants/features.js)
            la URL directa muestra el aviso de "registro cerrado" en vez del formulario. */}
        <Route
          path="/registro-beneficiario"
          element={AUTOREGISTRO_HABILITADO ? <SelfRegisterPatientPage /> : <RegistroCerradoPage />}
        />
        <Route path="/agendar-cita" element={<AppointmentBookingPage />} />

        {/* 4. ZONA DIRECTORA (Ruta oculta con PIN local) */}
        <Route path="/directora" element={<SoloEnElNavegador><DirectorDeliveryPage /></SoloEnElNavegador>} />

        {/* 4. Error 404 */}
        <Route path="*" element={<div className="p-10 text-center"><h1>404 - Página no encontrada</h1></div>} />
      </Routes>
    </AuthProvider>
  );
}

export default App;