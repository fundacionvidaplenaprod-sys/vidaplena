import { Navigate } from 'react-router-dom';
import { isStandalone } from '../../utils/appMode';

// Pantallas del personal (panel de administración, módulo de la directora): la app instalada es solo para
// beneficiarios, así que desde el ícono del teléfono se vuelve a la entrada de la app (/app).
export default function SoloEnElNavegador({ children }) {
    return isStandalone() ? <Navigate to="/app" replace /> : children;
}
