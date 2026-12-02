import { render, screen, waitFor } from '@testing-library/react';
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
  localStorage.setItem('token', 'token-de-30-dias');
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
    expect(localStorage.getItem('token')).toBe('token-de-30-dias');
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
  });
});
