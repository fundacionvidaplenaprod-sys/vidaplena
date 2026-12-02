import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import logo from '../assets/logo.png';

// Entrada de la app instalada (start_url del manifiesto): con la sesión abierta va directo al portal del
// beneficiario (o al panel, si es personal); sin sesión, al login. Nunca muestra la página pública.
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
    return <Navigate to={user.role === 'PACIENTE' ? '/mi-portal' : '/dashboard'} replace />;
}
