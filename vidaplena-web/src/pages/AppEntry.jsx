import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { SOLO_BENEFICIARIOS, esBeneficiario, isStandalone } from '../utils/appMode';
import logo from '../assets/logo.png';

// Entrada de la app instalada (start_url del manifiesto): con la sesión del beneficiario va directo a su portal;
// sin sesión, al login. Nunca muestra la página pública.
// La app es solo para beneficiarios: si hay una sesión del personal guardada (en Android la app comparte la sesión
// con Chrome), no abre el panel sino el login con el aviso, sin cerrar esa sesión del navegador.
export default function AppEntry() {
    const { user, loading } = useAuth();

    if (loading) {
        return (
            <div className="min-h-screen flex flex-col items-center justify-center bg-white gap-4" role="status">
                <img src={logo} alt="Fundación V.I.D.A. Plena" className="w-40 h-40 object-contain" />
                <p className="text-sm text-gray-500">Cargando…</p>
            </div>
        );
    }
    if (!user) return <Navigate to="/login" replace />;
    if (esBeneficiario(user)) return <Navigate to="/mi-portal" replace />;
    if (isStandalone()) return <Navigate to="/login" replace state={{ aviso: SOLO_BENEFICIARIOS }} />;
    return <Navigate to="/dashboard" replace />;
}
