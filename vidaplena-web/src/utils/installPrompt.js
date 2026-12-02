// Instalación de la app en Android (Chrome): el navegador avisa con `beforeinstallprompt` que se puede instalar,
// a veces antes de que el portal se dibuje, así que el aviso se guarda desde que arranca la página
// (`initInstallPrompt` en main.jsx) y el botón «Instalar» lo usa cuando el beneficiario lo toca.
// En iPhone no existe: allí se instala desde Compartir → «Agregar a pantalla de inicio».

let deferred = null;
let installed = false;
const listeners = new Set();

const notify = () => listeners.forEach((fn) => fn());

export function initInstallPrompt() {
    if (typeof window === 'undefined' || window.__vidaPlenaInstallPrompt) return;
    window.__vidaPlenaInstallPrompt = true;
    window.addEventListener('beforeinstallprompt', (event) => {
        event.preventDefault(); // el aviso lo muestra el portal, con su propio botón
        deferred = event;
        notify();
    });
    window.addEventListener('appinstalled', () => {
        installed = true;
        deferred = null;
        notify();
    });
}

export function subscribeInstallPrompt(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
}

/** `'disponible'` si Chrome ofrece instalar, `'instalada'` si se acaba de instalar, si no `null`. */
export function getInstallState() {
    if (installed) return 'instalada';
    return deferred ? 'disponible' : null;
}

/** Abre la ventana de instalación del teléfono; devuelve true si el beneficiario aceptó. */
export async function promptInstall() {
    if (!deferred) return false;
    const event = deferred;
    deferred = null; // el aviso sirve una sola vez
    notify();
    await event.prompt();
    const choice = await event.userChoice;
    if (choice?.outcome === 'accepted') {
        installed = true;
        notify();
        return true;
    }
    return false;
}

// Solo para las pruebas.
export function __resetInstallPrompt() {
    deferred = null;
    installed = false;
    listeners.clear();
}
