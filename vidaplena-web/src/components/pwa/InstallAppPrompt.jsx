import { useState, useSyncExternalStore } from 'react';
import { CheckCircle2, Download, Share, Smartphone, X } from 'lucide-react';
import { isAndroid, isInAppBrowser, isIos, isStandalone } from '../../utils/appMode';
import { getInstallState, promptInstall, subscribeInstallPrompt } from '../../utils/installPrompt';

// Invitación a instalar la app de la Fundación en el teléfono (portal del beneficiario y login).
// - Ya abierta desde la app, en computadora o si eligió «Ahora no» (por 30 días): no aparece.
// - Android (Chrome): botón «Instalar», cuando Chrome avisa que se puede (si ya la tiene instalada, no avisa).
// - iPhone: Apple no permite un botón; se explican los pasos de Compartir → «Agregar a pantalla de inicio».
// - Navegador interno de Facebook, WhatsApp, etc.: desde ahí no se puede; pide abrir la página en el navegador.

export const OCULTO_HASTA = 'vidaplena:instalar-app:oculto-hasta';
const DIAS_OCULTO = 30;

function ocultoAhora() {
    try {
        return Number(localStorage.getItem(OCULTO_HASTA) || 0) > Date.now();
    } catch {
        return false;
    }
}

function ocultarPorUnTiempo() {
    try {
        localStorage.setItem(OCULTO_HASTA, String(Date.now() + DIAS_OCULTO * 24 * 60 * 60 * 1000));
    } catch {
        // Sin almacenamiento (navegación privada): se oculta solo mientras siga en esta pantalla.
    }
}

function PasosIphone() {
    return (
        <ol className="mt-2 space-y-1.5 text-sm text-gray-700">
            <li className="flex items-center gap-2">
                <span className="font-bold text-vida-main">1.</span>
                Toque el botón Compartir
                <Share size={16} className="text-blue-600 shrink-0" aria-label="(el cuadrado con una flecha hacia arriba)" />
            </li>
            <li>
                <span className="font-bold text-vida-main">2.</span> Elija <b>«Agregar a pantalla de inicio»</b>.
            </li>
            <li>
                <span className="font-bold text-vida-main">3.</span> Toque <b>«Agregar»</b>.
            </li>
        </ol>
    );
}

export default function InstallAppPrompt({ className = '' }) {
    const estado = useSyncExternalStore(subscribeInstallPrompt, getInstallState, () => null);
    const [oculto, setOculto] = useState(ocultoAhora);
    const [instalando, setInstalando] = useState(false);

    if (oculto || isStandalone()) return null;
    const ios = isIos();
    if (!ios && !isAndroid()) return null;

    const cerrar = () => {
        ocultarPorUnTiempo();
        setOculto(true);
    };

    const instalar = async () => {
        setInstalando(true);
        try {
            await promptInstall();
        } finally {
            setInstalando(false);
        }
    };

    let cuerpo;
    if (estado === 'instalada') {
        cuerpo = (
            <p className="mt-1 text-sm text-gray-700 flex items-start gap-2">
                <CheckCircle2 size={18} className="text-green-600 shrink-0 mt-0.5" aria-hidden="true" />
                ¡Listo! Busque el ícono «Vida Plena» en la pantalla de inicio de su teléfono y entre desde ahí.
            </p>
        );
    } else if (isInAppBrowser()) {
        cuerpo = (
            <p className="mt-1 text-sm text-gray-700">
                Desde aquí no se puede instalar. Toque el menú (<b>⋮</b> o <b>···</b>) y elija{' '}
                <b>«Abrir en el navegador»</b> ({ios ? 'Safari' : 'Chrome'}); allí le aparecerá esta opción.
            </p>
        );
    } else if (ios) {
        cuerpo = (
            <>
                <p className="mt-1 text-sm text-gray-700">
                    Tenga el ícono de la Fundación en su iPhone y entre a su portal con un toque:
                </p>
                <PasosIphone />
            </>
        );
    } else if (estado === 'disponible') {
        cuerpo = (
            <>
                <p className="mt-1 text-sm text-gray-700">
                    Tenga el ícono de la Fundación en su teléfono y entre a su portal con un toque.
                </p>
                <button
                    type="button"
                    onClick={instalar}
                    disabled={instalando}
                    className="mt-3 inline-flex items-center gap-2 rounded-xl bg-vida-main px-4 py-2.5 text-sm font-bold text-white shadow hover:bg-vida-hover disabled:opacity-60"
                >
                    <Download size={18} aria-hidden="true" /> Instalar
                </button>
            </>
        );
    } else {
        return null; // Android sin aviso de Chrome: ya la tiene instalada o su navegador no lo permite
    }

    return (
        <section
            aria-label="Instalar la app de la Fundación"
            className={`relative rounded-2xl border border-vida-light/50 bg-vida-bg p-4 pr-10 text-left ${className}`}
        >
            <h2 className="flex items-center gap-2 font-bold text-vida-primary">
                <Smartphone size={18} aria-hidden="true" /> Instale la app de la Fundación
            </h2>
            {cuerpo}
            <button
                type="button"
                onClick={cerrar}
                aria-label={estado === 'instalada' ? 'Cerrar' : 'Ahora no'}
                title={estado === 'instalada' ? 'Cerrar' : 'Ahora no'}
                className="absolute right-2 top-2 rounded-lg p-1.5 text-gray-500 hover:bg-white hover:text-gray-800"
            >
                <X size={18} aria-hidden="true" />
            </button>
        </section>
    );
}
