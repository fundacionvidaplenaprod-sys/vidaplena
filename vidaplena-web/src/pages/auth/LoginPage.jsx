import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
// 👇 AQUÍ ESTÁ LA CLAVE: Subimos 2 niveles (../../)
import { useAuth } from '../../context/AuthContext';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Mail, Lock, LogIn } from 'lucide-react';
import logoVidaPlena from '../../assets/logo.png'; // Asegúrate que esta ruta sea real
// Interruptor del registro de beneficiarios (ver constants/features.js): con
// `false` este enlace se oculta y la ruta /registro-beneficiario muestra un aviso.
import { AUTOREGISTRO_HABILITADO } from '../../constants/features';
import { AVISO_SESION } from '../../api/axios';
import InstallAppPrompt from '../../components/pwa/InstallAppPrompt';
import { SOLO_BENEFICIARIOS, esBeneficiario, isStandalone } from '../../utils/appMode';
import PantallaDeCarga from '../../components/ui/PantallaDeCarga';

// Motivo por el que se cerró la sesión (vencida, cuenta desactivada…), que deja api/axios.js al volver al login.
function leerAvisoSesion() {
    try {
        return sessionStorage.getItem(AVISO_SESION) || '';
    } catch {
        return '';
    }
}

function mensajeDeError(error) {
    if (error?.code === 'SOLO_BENEFICIARIOS') return SOLO_BENEFICIARIOS;
    if (!error?.response) return 'No se pudo conectar. Revise su conexión a internet e intente de nuevo.';
    if (error.response.status === 403 && error.response.data?.detail) return error.response.data.detail;
    return 'Correo electrónico o contraseña incorrectos.';
}

export default function LoginPage() {
    const [showPassword, setShowPassword] = useState(false);
    const [loginError, setLoginError] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const location = useLocation();
    // Motivo al llegar: sesión cerrada (api/axios.js) o, dentro de la app, una sesión del personal (pages/AppEntry.jsx).
    const [avisoSesion, setAvisoSesion] = useState(() => leerAvisoSesion() || location.state?.aviso || '');
    // La app instalada es solo para beneficiarios: no muestra los accesos del personal ni los deja entrar.
    const enLaApp = isStandalone();
    const { register, handleSubmit, formState: { errors } } = useForm();
    const { login, user, loading } = useAuth();
    const navigate = useNavigate();

    useEffect(() => {
        try {
            sessionStorage.removeItem(AVISO_SESION); // el aviso se muestra una sola vez
        } catch {
            // sin almacenamiento
        }
    }, []);

    const onSubmit = async (data) => {
        try {
            setLoginError('');
            setAvisoSesion('');
            setIsLoading(true);
            // En la app, una cuenta del personal no entra (AuthContext ni guarda su sesión).
            const cuenta = await login(data, { soloBeneficiarios: enLaApp });

            // El beneficiario, directo a su portal; el personal, al panel (DashboardHome lo reparte según su rol).
            navigate(enLaApp || esBeneficiario(cuenta) ? '/mi-portal' : '/dashboard', { replace: true });

        } catch (error) {
            console.error("Error en Login:", error);
            setLoginError(mensajeDeError(error));
            // No es necesario alert si ya tienes toast, pero por seguridad:
            // alert("Error al iniciar sesión."); 
        } finally {
            setIsLoading(false);
        }
    };

    // Un beneficiario con la sesión abierta no vuelve a ver el formulario: si llega por «Iniciar sesión» de la página
    // principal o por un acceso directo al login, va directo a su portal (si no, cree que su sesión se cerró).
    if (loading) return <PantallaDeCarga />;
    if (esBeneficiario(user)) return <Navigate to="/mi-portal" replace />;

    return (
        <div className="min-h-screen w-full flex font-sans bg-white">
            {/* SECCIÓN IZQUIERDA (Branding) */}
            <div className="hidden md:flex md:w-1/2 bg-vida-primary relative overflow-hidden items-center justify-center p-12 text-white">
                <div className="absolute top-0 left-0 w-full h-full bg-gradient-to-br from-vida-primary to-vida-900 opacity-90 z-10"></div>
                <div className="relative z-20 text-center">
                    <div className="bg-white p-2 rounded-full w-72 h-72 mx-auto flex items-center justify-center mb-8 shadow-2xl overflow-hidden">
                        <img src={logoVidaPlena} alt="Logo" className="w-full h-full object-contain rounded-full" />
                    </div>
                    <h1 className="text-4xl font-bold mb-4">Fundación V.I.D.A. Plena</h1>
                    <p className="text-vida-light text-lg">Comprometidos con la salud y el bienestar.</p>
                </div>
            </div>

            {/* SECCIÓN DERECHA (Formulario) */}
            <div className="w-full md:w-1/2 flex items-center justify-center p-8 bg-white">
                <div className="w-full max-w-md">
                    <div className="md:hidden text-center mb-8">
                        <img src={logoVidaPlena} alt="Logo" className="h-16 w-auto mx-auto mb-4" />
                        <h2 className="text-2xl font-bold text-vida-primary">Bienvenido</h2>
                    </div>

                    <h2 className="hidden md:block text-3xl font-bold text-vida-primary mb-2">Iniciar Sesión</h2>
                    <p className="hidden md:block text-gray-500 mb-8">Ingresa tus credenciales para acceder.</p>

                    {avisoSesion && (
                        <p role="status" className="mb-6 text-sm font-medium text-amber-800 bg-amber-50 border border-amber-200 rounded-md p-3">
                            {avisoSesion}
                        </p>
                    )}

                    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-6">
                        <Input
                            label="Correo Electrónico"
                            type="email"
                            inputMode="email"
                            autoComplete="username"
                            autoCapitalize="none"
                            spellCheck={false}
                            icon={<Mail size={20} />}
                            {...register("email", { required: "Requerido" })}
                            error={errors.email}
                        />

                        <Input
                            label="Contraseña"
                            type={showPassword ? "text" : "password"}
                            autoComplete="current-password"
                            icon={<Lock size={20} />}
                            {...register("password", { required: "Requerido" })}
                            error={errors.password}
                        />

                        {loginError && (
                            <p className="text-red-500 text-sm -mt-4 mb-2 ml-1 font-medium bg-red-50 p-2 rounded-md border border-red-200">
                                {loginError}
                            </p>
                        )}

                        <div className="flex items-center -mt-2 mb-2 ml-1">
                            <input
                                type="checkbox"
                                id="showPassword"
                                className="mr-2 cursor-pointer accent-vida-primary"
                                checked={showPassword}
                                onChange={(e) => setShowPassword(e.target.checked)}
                            />
                            <label htmlFor="showPassword" className="text-sm text-gray-600 cursor-pointer">
                                Mostrar Contraseña
                            </label>
                        </div>

                        <Button type="submit" disabled={isLoading} className="mt-4 py-4 text-lg shadow-xl bg-vida-main text-white hover:bg-vida-hover disabled:opacity-70 disabled:cursor-not-allowed">
                            {isLoading ? 'Iniciando sesión...' : (
                                <>Entrar al Sistema <LogIn size={20} className="ml-2" /></>
                            )}
                        </Button>

                        {AUTOREGISTRO_HABILITADO && (
                            <div className="mt-6 text-center">
                                <button
                                    type="button"
                                    onClick={() => navigate('/registro-beneficiario')}
                                    className="text-sm font-bold text-vida-main hover:text-vida-primary transition-colors underline"
                                >
                                    ¿Eres beneficiario de la Fundación? Haz clic aquí para registrarte
                                </button>
                            </div>
                        )}

                        {!enLaApp && (
                            <div className="mt-3 text-center">
                                <button
                                    type="button"
                                    onClick={() => navigate('/directora')}
                                    className="text-sm font-medium text-gray-400 hover:text-vida-primary transition-colors underline"
                                >
                                    Acceso rápido: Módulo de Directora
                                </button>
                            </div>
                        )}
                    </form>

                    <InstallAppPrompt className="mt-8" />
                </div>
            </div>
        </div>
    );
}