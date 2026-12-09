import logo from '../../assets/logo.png';

// Logo mientras se revisa la sesión guardada al abrir: así no aparece un instante el login o la página equivocada.
export default function PantallaDeCarga() {
    return (
        <div className="min-h-screen flex flex-col items-center justify-center bg-white gap-4" role="status">
            <img src={logo} alt="Fundación V.I.D.A. Plena" className="w-40 h-40 object-contain" />
            <p className="text-sm text-gray-500">Cargando…</p>
        </div>
    );
}
