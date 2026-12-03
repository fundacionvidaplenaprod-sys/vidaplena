import { act, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { AxiosError } from 'axios';
import { AuthProvider, useAuth } from '../context/AuthContext';

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock('../api/axios', () => ({ default: api }));

function QuienEsta() {
  const { user, isAuthenticated, loading } = useAuth();
  if (loading) return <p>verificando</p>;
  return <p>{isAuthenticated ? `con sesión: ${user.email}` : 'sin sesión'}</p>;
}

const abrirApp = () =>
  render(
    <AuthProvider>
      <QuienEsta />
    </AuthProvider>
  );

beforeEach(() => {
  localStorage.setItem('token', 'token-guardado');
  localStorage.setItem('user', JSON.stringify({ email: 'ana@correo.com', role: 'PACIENTE' }));
});

afterEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
});

describe('Sesión guardada al abrir la app', () => {
  it('sin internet se mantiene la sesión (la app abre igual)', async () => {
    api.get.mockRejectedValue(new AxiosError('Network Error', 'ERR_NETWORK'));
    abrirApp();
    expect(await screen.findByText('con sesión: ana@correo.com')).toBeInTheDocument();
    expect(localStorage.getItem('token')).toBe('token-guardado');
  });

  it('si el servidor falla un momento (por ejemplo mientras se actualiza) no se cierra', async () => {
    api.get.mockRejectedValue(
      new AxiosError('502', 'ERR_BAD_RESPONSE', {}, null, { status: 502, data: {}, headers: {}, config: {} })
    );
    abrirApp();
    expect(await screen.findByText('con sesión: ana@correo.com')).toBeInTheDocument();
    expect(localStorage.getItem('token')).toBe('token-guardado');
  });

  it('si el servidor la rechaza (vencida o cuenta desactivada) se cierra', async () => {
    api.get.mockRejectedValue(
      new AxiosError('401', 'ERR_BAD_REQUEST', {}, null, { status: 401, data: {}, headers: {}, config: {} })
    );
    abrirApp();
    expect(await screen.findByText('sin sesión')).toBeInTheDocument();
    await waitFor(() => expect(localStorage.getItem('token')).toBeNull());
  });

  it('con internet usa los datos frescos del servidor', async () => {
    api.get.mockResolvedValue({ data: { email: 'ana.nueva@correo.com', role: 'PACIENTE' } });
    abrirApp();
    expect(await screen.findByText('con sesión: ana.nueva@correo.com')).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith('/users/me');
    // y los guarda para la próxima vez que abra sin internet
    expect(JSON.parse(localStorage.getItem('user')).email).toBe('ana.nueva@correo.com');
  });
});

describe('Renovación de la sesión del beneficiario', () => {
  const conCuenta = (cuenta) => api.get.mockResolvedValue({ data: cuenta });

  it('al abrir la app recibe una sesión nueva, así no vuelve a ingresar mientras la use', async () => {
    conCuenta({ email: 'ana@correo.com', role: 'PACIENTE' });
    api.post.mockResolvedValue({ data: { access_token: 'token-renovado', token_type: 'bearer' } });
    abrirApp();
    expect(await screen.findByText('con sesión: ana@correo.com')).toBeInTheDocument();
    await waitFor(() => expect(localStorage.getItem('token')).toBe('token-renovado'));
    expect(api.post).toHaveBeenCalledWith('/login/refresh-token');
  });

  it('el personal no la renueva (en la web sigue durando 2 horas)', async () => {
    conCuenta({ email: 'admin@vidaplena.org', role: 'SUPER_ADMIN' });
    abrirApp();
    expect(await screen.findByText('con sesión: admin@vidaplena.org')).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
    expect(localStorage.getItem('token')).toBe('token-guardado');
  });

  it('si la renovación falla sigue con la sesión que tiene', async () => {
    conCuenta({ email: 'ana@correo.com', role: 'PACIENTE' });
    api.post.mockRejectedValue(new AxiosError('Network Error', 'ERR_NETWORK'));
    abrirApp();
    expect(await screen.findByText('con sesión: ana@correo.com')).toBeInTheDocument();
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(localStorage.getItem('token')).toBe('token-guardado');
  });

  it('si tocó «Salir» mientras se renovaba, la sesión no vuelve', async () => {
    conCuenta({ email: 'ana@correo.com', role: 'PACIENTE' });
    let responder;
    api.post.mockReturnValue(new Promise((resolve) => { responder = resolve; }));
    abrirApp();
    await waitFor(() => expect(api.post).toHaveBeenCalled());

    localStorage.removeItem('token');
    await act(async () => responder({ data: { access_token: 'token-renovado' } }));

    expect(localStorage.getItem('token')).toBeNull();
  });
});

describe('Login', () => {
  let auth;
  function Capturar() {
    auth = useAuth();
    return null;
  }

  // El token nuevo trae la cuenta con la que se ingresa; el guardado, la sesión anterior del teléfono.
  const servidorCon = (cuentaNueva) => {
    api.post.mockImplementation(async (url) => ({
      data: { access_token: url === '/login/refresh-token' ? 'token-renovado' : 'token-nuevo', token_type: 'bearer' },
    }));
    api.get.mockImplementation(async (_url, config) =>
      config?.headers?.Authorization === 'Bearer token-nuevo'
        ? { data: cuentaNueva }
        : { data: { email: 'ana@correo.com', role: 'PACIENTE' } }
    );
  };

  const abrir = async () => {
    render(
      <AuthProvider>
        <Capturar />
        <QuienEsta />
      </AuthProvider>
    );
    await screen.findByText(/con sesión|sin sesión/);
    // la sesión guardada (de un beneficiario) se renovó al abrir
    await waitFor(() => expect(localStorage.getItem('token')).toBe('token-renovado'));
  };

  it('desde la app, una cuenta del personal no entra y no se toca la sesión guardada', async () => {
    servidorCon({ email: 'admin@vidaplena.org', role: 'SUPER_ADMIN' });
    await abrir();

    await expect(
      act(() => auth.login({ email: 'admin@vidaplena.org', password: 'x' }, { soloBeneficiarios: true }))
    ).rejects.toMatchObject({ code: 'SOLO_BENEFICIARIOS' });

    expect(api.get).toHaveBeenCalledWith('/users/me', { headers: { Authorization: 'Bearer token-nuevo' } });
    expect(localStorage.getItem('token')).toBe('token-renovado');
    expect(screen.getByText('con sesión: ana@correo.com')).toBeInTheDocument();
  });

  it('desde la app, el beneficiario entra y queda su sesión', async () => {
    servidorCon({ email: 'luis@correo.com', role: 'PACIENTE' });
    await abrir();

    await act(() => auth.login({ email: 'luis@correo.com', password: '1234567' }, { soloBeneficiarios: true }));

    expect(localStorage.getItem('token')).toBe('token-nuevo');
    expect(screen.getByText('con sesión: luis@correo.com')).toBeInTheDocument();
  });

  it('en el navegador el personal sigue entrando', async () => {
    servidorCon({ email: 'admin@vidaplena.org', role: 'SUPER_ADMIN' });
    await abrir();

    await act(() => auth.login({ email: 'admin@vidaplena.org', password: 'x' }));

    expect(localStorage.getItem('token')).toBe('token-nuevo');
    expect(screen.getByText('con sesión: admin@vidaplena.org')).toBeInTheDocument();
  });
});
