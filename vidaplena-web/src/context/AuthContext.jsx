import React, { createContext, useState, useContext, useEffect } from 'react';
import client from '../api/axios';
import { SOLO_BENEFICIARIOS, esBeneficiario } from '../utils/appMode';

const AuthContext = createContext();

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth debe usarse dentro de un AuthProvider');
  return context;
};

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);

  // Cerrar sesión (se declara antes de usarla al verificar la sesión guardada)
  const logout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setUser(null);
    setIsAuthenticated(false);
  };

  // El beneficiario renueva su sesión cada vez que abre la app o su portal: mientras la use no vuelve a ingresar.
  // Si la renovación falla (sin internet, el servidor reiniciándose) sigue con la que tiene; un 401 lo maneja axios.
  const renovarSesion = async (token) => {
    try {
      const { data } = await client.post('/login/refresh-token');
      // Si mientras tanto tocó «Salir» o ingresó con otra cuenta, no se pisa nada.
      if (data?.access_token && localStorage.getItem('token') === token) {
        localStorage.setItem('token', data.access_token);
      }
    } catch {
      // se mantiene la sesión actual
    }
  };

  // 1. Verificar si ya hay sesión al abrir la app
  useEffect(() => {
    const checkLogin = async () => {
      const token = localStorage.getItem('token');
      if (token) {
        try {
          // Intentamos obtener los datos del usuario usando el token guardado
          const { data } = await client.get('/users/me');
          localStorage.setItem('user', JSON.stringify(data));
          setUser(data);
          setIsAuthenticated(true);
          if (esBeneficiario(data)) renovarSesion(token);
        } catch (error) {
          if (error?.response?.status === 401) {
            // La API rechazó la sesión (venció, no es válida o la cuenta se desactivó): se cierra.
            logout();
          } else {
            // Sin internet o el servidor falló un momento (por ejemplo mientras se actualiza): se mantiene la sesión
            // guardada. La app del teléfono puede abrirse sin conexión.
            let cached = null;
            try {
              cached = JSON.parse(localStorage.getItem('user') || 'null');
            } catch {
              cached = null;
            }
            if (cached) {
              setUser(cached);
              setIsAuthenticated(true);
            }
          }
        }
      }
      setLoading(false);
    };
    checkLogin();
  }, []);

// 2. Login. Con `soloBeneficiarios` (la app instalada en el teléfono) una cuenta del personal no entra:
// se revisa el rol con el token nuevo ANTES de guardarlo, así no se pisa ninguna sesión guardada.
const login = async (data, { soloBeneficiarios = false } = {}) => {
  try {
    const { email, password } = data;

    const formData = new URLSearchParams();
    formData.append('username', email); // FastAPI usa 'username'
    formData.append('password', password);

    const res = await client.post('/login/access-token', formData, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
    });
    const { access_token } = res.data;

    const { data: userData } = await client.get('/users/me', {
      headers: { Authorization: `Bearer ${access_token}` }
    });
    if (soloBeneficiarios && !esBeneficiario(userData)) {
      throw Object.assign(new Error(SOLO_BENEFICIARIOS), { code: 'SOLO_BENEFICIARIOS' });
    }

    // Guardamos token, usuario en Storage y Estado
    localStorage.setItem('token', access_token);
    localStorage.setItem('user', JSON.stringify(userData));
    setUser(userData);
    setIsAuthenticated(true);
    
    return userData; // Devolvemos el usuario para que el LoginPage sepa qué hacer

  } catch (error) {
    console.error("Error Login:", error);
    // No usamos toast aquí para dejar que LoginPage decida si mostrar error o no,
    // pero lanzamos el error para que LoginPage sepa que falló.
    throw error;
  }
};

  return (
    <AuthContext.Provider value={{ user, login, logout, isAuthenticated, loading }}>
      {children}
    </AuthContext.Provider>
  );
};