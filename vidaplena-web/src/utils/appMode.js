// Cómo se está usando el portal: como app instalada en el teléfono o en el navegador, y en qué teléfono.

// La app instalada es solo para beneficiarios: el personal (super admin, registradores, evaluadores…) entra desde
// el navegador. No es una medida de seguridad (las cuentas del personal funcionan igual en el navegador), sino
// que la app del teléfono no abre el panel de administración.
export const SOLO_BENEFICIARIOS =
    'Esta app es solo para beneficiarios. El personal de la Fundación ingresa desde el navegador.';

export const esBeneficiario = (user) => user?.role === 'PACIENTE';

const ua = () => (typeof navigator === 'undefined' ? '' : navigator.userAgent || '');

/** Abierto desde el ícono de la app (pantalla completa, sin barra del navegador). */
export function isStandalone() {
    if (typeof window === 'undefined') return false;
    const media = window.matchMedia?.('(display-mode: standalone)');
    return Boolean(media?.matches || window.navigator?.standalone === true);
}

/** iPhone o iPad (el iPad moderno se presenta como Mac con pantalla táctil). */
export function isIos() {
    const agent = ua();
    if (/iPhone|iPad|iPod/i.test(agent)) return true;
    return /Macintosh/i.test(agent) && (navigator.maxTouchPoints || 0) > 1;
}

export function isAndroid() {
    return /Android/i.test(ua());
}

export function isPhone() {
    return isIos() || isAndroid();
}

/** Navegador interno de Facebook, Instagram, WhatsApp, TikTok o Line: desde ahí no se puede instalar. */
export function isInAppBrowser() {
    return /FBAN|FBAV|FB_IAB|FBIOS|Instagram|WhatsApp|TikTok|musical_ly|BytedanceWebview|\bLine\//i.test(ua());
}
