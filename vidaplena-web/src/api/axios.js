import axios from 'axios';

// 1. Crear la instancia BÁSICA (sin token aún)
const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000', // Usa la variable de entorno
  headers: {
    'Content-Type': 'application/json',
  },
});

// 2. AGREGAR INTERCEPTOR (La Magia ✨)
// Esto se ejecuta JUSTO ANTES de enviar cualquier petición
client.interceptors.request.use(
  (config) => {
    // Leemos el token FRESCO del localStorage cada vez
    const token = localStorage.getItem('token');
    
    // Si la petición ya trae su token (el login lo revisa antes de guardarlo), se respeta.
    if (token && !config.headers.Authorization) {
      // Si existe, lo inyectamos en la cabecera
      config.headers.Authorization = `Bearer ${token}`;
    }
    
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 3. SESIÓN TERMINADA
// La API responde 401 cuando el token venció (2 horas el personal; el beneficiario, 6 meses sin abrir la app, que la
// renueva cada vez), no es válido o la cuenta se desactivó: se cierra la sesión guardada y, si estaba en una pantalla
// con sesión, vuelve al login, que muestra el motivo. Solo el 401 cierra la sesión: un error del servidor no.
// El 401 del propio login (correo o contraseña incorrectos) lo maneja el formulario.
export const AVISO_SESION = 'vidaplena:aviso-sesion';
const RUTAS_CON_SESION = ['/dashboard', '/mi-portal', '/mi-evaluacion-social', '/app'];
// `irAlLogin` se puede reemplazar en las pruebas (jsdom no navega).
export const sesion = { cerrando: false, irAlLogin: () => window.location.replace('/login') };

export function terminarSesion(motivo) {
  localStorage.removeItem('token');
  localStorage.removeItem('user');
  try {
    sessionStorage.setItem(AVISO_SESION, motivo || 'Su sesión terminó. Ingrese de nuevo.');
  } catch {
    // sin almacenamiento: el login se muestra sin el aviso
  }
  const ruta = window.location.pathname;
  if (!sesion.cerrando && RUTAS_CON_SESION.some((r) => ruta === r || ruta.startsWith(`${r}/`))) {
    sesion.cerrando = true; // varios pedidos pueden fallar a la vez: se redirige una sola vez
    sesion.irAlLogin();
  }
}

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const config = error?.config || {};
    const conSesion = Boolean(config.headers?.Authorization);
    const esLogin = String(config.url || '').includes('/login/access-token');
    if (error?.response?.status === 401 && conSesion && !esLogin) {
      terminarSesion(error.response.data?.detail);
    }
    return Promise.reject(error);
  }
);

export default client;