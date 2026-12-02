import { useSyncExternalStore } from 'react';
import { WifiOff } from 'lucide-react';

// Aviso fijo arriba cuando el teléfono se queda sin internet (la app abre igual, pero sin datos nuevos).

function subscribe(callback) {
    window.addEventListener('online', callback);
    window.addEventListener('offline', callback);
    return () => {
        window.removeEventListener('online', callback);
        window.removeEventListener('offline', callback);
    };
}

const enLinea = () => navigator.onLine !== false;

export default function OfflineNotice() {
    const online = useSyncExternalStore(subscribe, enLinea, () => true);
    if (online) return null;
    return (
        <div
            role="status"
            className="fixed inset-x-0 top-0 z-[100] flex items-center justify-center gap-2 bg-gray-900 px-4 py-2 text-center text-sm font-medium text-white shadow-lg"
        >
            <WifiOff size={16} aria-hidden="true" className="shrink-0" />
            Sin conexión a internet. Revise su conexión e intente de nuevo.
        </div>
    );
}
