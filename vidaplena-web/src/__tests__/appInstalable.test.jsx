import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AxiosError } from 'axios';
import InstallAppPrompt, { OCULTO_HASTA } from '../components/pwa/InstallAppPrompt';
import OfflineNotice from '../components/pwa/OfflineNotice';
import SoloEnElNavegador from '../components/pwa/SoloEnElNavegador';
import AppEntry from '../pages/AppEntry';
import LoginPage from '../pages/auth/LoginPage';
import MyDocumentsPage from '../pages/patients/MyDocumentsPage';
import client, { AVISO_SESION, sesion } from '../api/axios';
import { __resetInstallPrompt, initInstallPrompt } from '../utils/installPrompt';

const auth = vi.hoisted(() => ({ value: { user: null, loading: false, login: vi.fn() } }));
vi.mock('../context/AuthContext', () => ({ useAuth: () => auth.value }));

const UA = {
  android: 'Mozilla/5.0 (Linux; Android 14; SM-A145M) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36',
  iphone: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1',
  facebook: 'Mozilla/5.0 (Linux; Android 14; SM-A145M) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/480.0.0.0;]',
  computadora: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36',
};

function usarTelefono(ua, { standalone = false } = {}) {
  vi.spyOn(window.navigator, 'userAgent', 'get').mockReturnValue(ua);
  window.matchMedia = vi.fn(() => ({ matches: standalone, addEventListener() {}, removeEventListener() {} }));
}

// Chrome avisa que se puede instalar; el prompt real abre la ventana del teléfono.
function chromeOfreceInstalar(outcome = 'accepted') {
  const evento = new Event('beforeinstallprompt');
  evento.prompt = vi.fn(() => Promise.resolve());
  evento.userChoice = Promise.resolve({ outcome });
  act(() => {
    window.dispatchEvent(evento);
  });
  return evento;
}

beforeAll(() => initInstallPrompt());

afterEach(() => {
  vi.restoreAllMocks();
  delete window.matchMedia;
  __resetInstallPrompt();
  localStorage.clear();
  sessionStorage.clear();
  window.history.pushState({}, '', '/');
});

describe('Invitación a instalar la app', () => {
  it('en Android muestra «Instalar» cuando Chrome lo ofrece y abre la ventana de instalación', async () => {
    usarTelefono(UA.android);
    const { container } = render(<InstallAppPrompt />);
    expect(container).toBeEmptyDOMElement(); // sin el aviso de Chrome (p. ej. ya instalada) no aparece

    const evento = chromeOfreceInstalar();
    fireEvent.click(screen.getByRole('button', { name: /Instalar/ }));

    expect(evento.prompt).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(/Busque el ícono «Vida Plena»/)).toBeInTheDocument();
  });

  it('en iPhone explica los pasos de Compartir → «Agregar a pantalla de inicio»', () => {
    usarTelefono(UA.iphone);
    render(<InstallAppPrompt />);

    expect(screen.getByRole('region', { name: 'Instalar la app de la Fundación' })).toBeInTheDocument();
    expect(screen.getByText(/Toque el botón Compartir/)).toBeInTheDocument();
    expect(screen.getByText('«Agregar a pantalla de inicio»')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Instalar/ })).not.toBeInTheDocument();
  });

  it('desde el navegador de Facebook o WhatsApp pide abrir la página en el navegador', () => {
    usarTelefono(UA.facebook);
    render(<InstallAppPrompt />);
    expect(screen.getByText('«Abrir en el navegador»')).toBeInTheDocument();
    expect(screen.getByText(/Chrome/)).toBeInTheDocument();
  });

  it('no aparece dentro de la app instalada ni en la computadora', () => {
    usarTelefono(UA.iphone, { standalone: true });
    const { container, unmount } = render(<InstallAppPrompt />);
    expect(container).toBeEmptyDOMElement();
    unmount();

    usarTelefono(UA.computadora);
    const otro = render(<InstallAppPrompt />);
    chromeOfreceInstalar(); // Chrome de escritorio también lo ofrece, pero es para el teléfono
    expect(otro.container).toBeEmptyDOMElement();
  });

  it('«Ahora no» la oculta por 30 días', () => {
    usarTelefono(UA.iphone);
    const { unmount } = render(<InstallAppPrompt />);
    fireEvent.click(screen.getByRole('button', { name: 'Ahora no' }));

    expect(screen.queryByRole('region', { name: 'Instalar la app de la Fundación' })).not.toBeInTheDocument();
    const dias = (Number(localStorage.getItem(OCULTO_HASTA)) - Date.now()) / 86400000;
    expect(dias).toBeGreaterThan(29.9);
    unmount();

    render(<InstallAppPrompt />);
    expect(screen.queryByRole('region', { name: 'Instalar la app de la Fundación' })).not.toBeInTheDocument();
  });
});

describe('Entrada de la app (/app)', () => {
  const abrir = () =>
    render(
      <MemoryRouter initialEntries={['/app']}>
        <Routes>
          <Route path="/app" element={<AppEntry />} />
          <Route path="/login" element={<p>login</p>} />
          <Route path="/mi-portal" element={<p>portal</p>} />
          <Route path="/dashboard" element={<p>panel</p>} />
        </Routes>
      </MemoryRouter>
    );

  it('con la sesión del beneficiario abierta entra directo a su portal', () => {
    auth.value = { user: { role: 'PACIENTE' }, loading: false };
    abrir();
    expect(screen.getByText('portal')).toBeInTheDocument();
  });

  it('sin sesión va al login y el personal va a su panel', () => {
    auth.value = { user: null, loading: false };
    const { unmount } = abrir();
    expect(screen.getByText('login')).toBeInTheDocument();
    unmount();

    auth.value = { user: { role: 'REGISTRADOR' }, loading: false };
    abrir();
    expect(screen.getByText('panel')).toBeInTheDocument();
  });

  it('en la app, una sesión del personal no abre el panel: va al login con el aviso', () => {
    usarTelefono(UA.android, { standalone: true });
    for (const role of ['SUPER_ADMIN', 'REGISTRADOR', 'EVALUADOR_SOCIAL']) {
      auth.value = { user: { role }, loading: false, login: vi.fn() };
      const { unmount } = render(
        <MemoryRouter initialEntries={['/app']}>
          <Routes>
            <Route path="/app" element={<AppEntry />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/dashboard" element={<p>panel</p>} />
          </Routes>
        </MemoryRouter>
      );
      expect(screen.queryByText('panel')).not.toBeInTheDocument();
      expect(screen.getByRole('status')).toHaveTextContent('Esta app es solo para beneficiarios');
      unmount();
    }
  });

  it('mientras verifica la sesión muestra el logo', () => {
    auth.value = { user: null, loading: true };
    abrir();
    expect(screen.getByRole('status')).toHaveTextContent('Cargando');
  });
});

describe('Sesión terminada', () => {
  const respuesta401 = (detail) => async (config) => {
    throw new AxiosError('401', 'ERR_BAD_REQUEST', config, null, { status: 401, data: { detail }, headers: {}, config });
  };

  beforeEach(() => {
    sesion.cerrando = false;
    sesion.irAlLogin = vi.fn();
  });

  it('si la API responde 401 en el portal, borra la sesión y vuelve al login con el motivo', async () => {
    window.history.pushState({}, '', '/mi-portal');
    localStorage.setItem('token', 'vencido');
    localStorage.setItem('user', '{"role":"PACIENTE"}');

    await expect(client.get('/patients/me', { adapter: respuesta401('Su sesión terminó. Ingrese de nuevo.') })).rejects.toThrow();

    expect(localStorage.getItem('token')).toBeNull();
    expect(localStorage.getItem('user')).toBeNull();
    expect(sessionStorage.getItem(AVISO_SESION)).toBe('Su sesión terminó. Ingrese de nuevo.');
    expect(sesion.irAlLogin).toHaveBeenCalledTimes(1);
  });

  // Un teléfono a la vez: si ingresaron con su cuenta en otro teléfono, al abrir la app aquí se cierra y dice por qué.
  it('si su cuenta se abrió en otro teléfono, al renovar se cierra la sesión de este y muestra el motivo', async () => {
    const motivo = 'Su cuenta se abrió en otro teléfono y aquí se cerró la sesión. Si este es su teléfono, ingrese de nuevo; si usted no fue, comuníquese con la Fundación.';
    window.history.pushState({}, '', '/app');
    localStorage.setItem('token', 'del-primer-telefono');
    localStorage.setItem('user', '{"role":"PACIENTE"}');

    await expect(client.post('/login/refresh-token', null, { adapter: respuesta401(motivo) })).rejects.toThrow();

    expect(localStorage.getItem('token')).toBeNull();
    expect(sessionStorage.getItem(AVISO_SESION)).toBe(motivo);
    expect(sesion.irAlLogin).toHaveBeenCalledTimes(1);
  });

  it('en la página pública solo limpia la sesión guardada, sin llevar al login', async () => {
    localStorage.setItem('token', 'vencido');
    await expect(client.get('/users/me', { adapter: respuesta401('x') })).rejects.toThrow();
    expect(localStorage.getItem('token')).toBeNull();
    expect(sesion.irAlLogin).not.toHaveBeenCalled();
  });

  it('el 401 del login (contraseña incorrecta) no cierra nada: lo maneja el formulario', async () => {
    window.history.pushState({}, '', '/mi-portal');
    localStorage.setItem('token', 'otro');
    await expect(client.post('/login/access-token', {}, { adapter: respuesta401('Email o contraseña incorrectos') })).rejects.toThrow();
    expect(localStorage.getItem('token')).toBe('otro');
    expect(sesion.irAlLogin).not.toHaveBeenCalled();
  });
});

describe('Login', () => {
  const abrirLogin = () =>
    render(
      <MemoryRouter initialEntries={['/login']}>
        <LoginPage />
      </MemoryRouter>
    );

  const ingresar = () => {
    fireEvent.change(screen.getByLabelText('Correo Electrónico'), { target: { value: 'ana@correo.com' } });
    fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: '1234567' } });
    fireEvent.click(screen.getByRole('button', { name: /Entrar al Sistema/ }));
  };

  it('muestra una sola vez por qué se cerró la sesión', () => {
    sessionStorage.setItem(AVISO_SESION, 'Su sesión terminó. Ingrese de nuevo.');
    auth.value = { user: null, loading: false, login: vi.fn() };
    abrirLogin();
    expect(screen.getByRole('status')).toHaveTextContent('Su sesión terminó. Ingrese de nuevo.');
    expect(sessionStorage.getItem(AVISO_SESION)).toBeNull();
  });

  it('el teléfono puede recordar el correo y la contraseña', () => {
    auth.value = { user: null, loading: false, login: vi.fn() };
    abrirLogin();
    expect(screen.getByLabelText('Correo Electrónico')).toHaveAttribute('autocomplete', 'username');
    expect(screen.getByLabelText('Contraseña')).toHaveAttribute('autocomplete', 'current-password');
  });

  it('con la cuenta desactivada muestra el motivo; sin internet, que revise su conexión', async () => {
    const login = vi.fn().mockRejectedValueOnce(
      new AxiosError('403', 'ERR_BAD_REQUEST', {}, null, {
        status: 403, data: { detail: 'Su cuenta está desactivada. Comuníquese con la Fundación.' }, headers: {}, config: {},
      })
    );
    login.mockRejectedValueOnce(new AxiosError('Network Error', 'ERR_NETWORK'));
    auth.value = { user: null, loading: false, login };
    abrirLogin();

    ingresar();
    expect(await screen.findByText('Su cuenta está desactivada. Comuníquese con la Fundación.')).toBeInTheDocument();
    ingresar();
    expect(await screen.findByText(/No se pudo conectar/)).toBeInTheDocument();
  });

  it('dentro de la app no muestra el acceso de la directora', () => {
    auth.value = { user: null, loading: false, login: vi.fn() };
    usarTelefono(UA.android, { standalone: true });
    abrirLogin();
    expect(screen.queryByText(/Módulo de Directora/)).not.toBeInTheDocument();
  });

  it('en el navegador el acceso de la directora sigue estando', () => {
    auth.value = { user: null, loading: false, login: vi.fn() };
    abrirLogin();
    expect(screen.getByText(/Módulo de Directora/)).toBeInTheDocument();
  });

  const abrirLoginConDestinos = () =>
    render(
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/mi-portal" element={<p>portal</p>} />
          <Route path="/dashboard" element={<p>panel</p>} />
        </Routes>
      </MemoryRouter>
    );

  it('dentro de la app, una cuenta del personal no puede ingresar', async () => {
    usarTelefono(UA.android, { standalone: true });
    const login = vi.fn().mockRejectedValue(
      Object.assign(new Error('solo beneficiarios'), { code: 'SOLO_BENEFICIARIOS' })
    );
    auth.value = { user: null, loading: false, login };
    abrirLoginConDestinos();

    ingresar();
    expect(await screen.findByText(/Esta app es solo para beneficiarios/)).toBeInTheDocument();
    expect(login).toHaveBeenCalledWith(expect.anything(), { soloBeneficiarios: true });
    expect(screen.queryByText('panel')).not.toBeInTheDocument();
  });

  it('dentro de la app, el beneficiario entra directo a su portal', async () => {
    usarTelefono(UA.android, { standalone: true });
    const login = vi.fn().mockResolvedValue({ role: 'PACIENTE' });
    auth.value = { user: null, loading: false, login };
    abrirLoginConDestinos();

    ingresar();
    expect(await screen.findByText('portal')).toBeInTheDocument();
  });

  it('en el navegador el personal sigue ingresando a su panel', async () => {
    const login = vi.fn().mockResolvedValue({ role: 'SUPER_ADMIN' });
    auth.value = { user: null, loading: false, login };
    abrirLoginConDestinos();

    ingresar();
    expect(await screen.findByText('panel')).toBeInTheDocument();
    expect(login).toHaveBeenCalledWith(expect.anything(), { soloBeneficiarios: false });
  });

  it('en el navegador el beneficiario entra directo a su portal', async () => {
    const login = vi.fn().mockResolvedValue({ role: 'PACIENTE' });
    auth.value = { user: null, loading: false, login };
    abrirLoginConDestinos();

    ingresar();
    expect(await screen.findByText('portal')).toBeInTheDocument();
  });

  // Entra a la página principal, toca «Iniciar sesión» y antes veía el formulario vacío: creía que su sesión se cerró.
  it('con la sesión del beneficiario abierta no vuelve a pedir el ingreso: va a su portal', () => {
    for (const standalone of [false, true]) {
      usarTelefono(UA.android, { standalone });
      auth.value = { user: { role: 'PACIENTE' }, loading: false, login: vi.fn() };
      const { unmount } = abrirLoginConDestinos();
      expect(screen.getByText('portal')).toBeInTheDocument();
      expect(screen.queryByLabelText('Correo Electrónico')).not.toBeInTheDocument();
      unmount();
    }
  });

  it('mientras revisa la sesión guardada muestra el logo, no el formulario', () => {
    auth.value = { user: null, loading: true, login: vi.fn() };
    abrirLogin();
    expect(screen.getByRole('status')).toHaveTextContent('Cargando');
    expect(screen.queryByLabelText('Correo Electrónico')).not.toBeInTheDocument();
  });

  it('el personal con sesión en el navegador sigue viendo el login (puede cambiar de cuenta)', () => {
    auth.value = { user: { role: 'REGISTRADOR' }, loading: false, login: vi.fn() };
    abrirLoginConDestinos();
    expect(screen.getByLabelText('Correo Electrónico')).toBeInTheDocument();
    expect(screen.queryByText('panel')).not.toBeInTheDocument();
  });
});

describe('Pantallas del personal dentro de la app', () => {
  const abrir = (ruta) =>
    render(
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/app" element={<p>entrada de la app</p>} />
          <Route path="/dashboard/*" element={<SoloEnElNavegador><p>panel</p></SoloEnElNavegador>} />
          <Route path="/directora" element={<SoloEnElNavegador><p>directora</p></SoloEnElNavegador>} />
        </Routes>
      </MemoryRouter>
    );

  it('desde la app, el panel y el módulo de la directora vuelven a la entrada de la app', () => {
    usarTelefono(UA.android, { standalone: true });
    for (const ruta of ['/dashboard', '/dashboard/usuarios', '/directora']) {
      const { unmount } = abrir(ruta);
      expect(screen.getByText('entrada de la app')).toBeInTheDocument();
      unmount();
    }
  });

  it('en el navegador se abren normalmente', () => {
    const { unmount } = abrir('/dashboard/usuarios');
    expect(screen.getByText('panel')).toBeInTheDocument();
    unmount();
    abrir('/directora');
    expect(screen.getByText('directora')).toBeInTheDocument();
  });
});

describe('Sin conexión', () => {
  it('avisa cuando el teléfono se queda sin internet y se quita al volver', async () => {
    const online = vi.spyOn(window.navigator, 'onLine', 'get').mockReturnValue(false);
    render(<OfflineNotice />);
    expect(screen.getByRole('status')).toHaveTextContent('Sin conexión a internet');

    online.mockReturnValue(true);
    act(() => {
      window.dispatchEvent(new Event('online'));
    });
    await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
  });
});

describe('Portal del beneficiario', () => {
  it('muestra arriba el nombre de quien ingresó', async () => {
    auth.value = { user: { role: 'PACIENTE' }, loading: false, logout: vi.fn() };
    const noEncontrado = (url) =>
      new AxiosError('404', 'ERR_BAD_REQUEST', { url }, null, { status: 404, data: {}, headers: {}, config: {} });
    vi.spyOn(client, 'get').mockImplementation(async (url) => {
      if (url === '/patients/me') {
        return { data: { id: 7, ci: '1234567', nombres: 'Rosa', ap_paterno: 'Mamani', ap_materno: 'Quispe', estado: 'ACTIVO' } };
      }
      if (url.startsWith('/contributions') || url.includes('deliveries') || url.includes('notices')) return { data: [] };
      throw noEncontrado(url);
    });
    render(
      <MemoryRouter initialEntries={['/mi-portal']}>
        <MyDocumentsPage />
      </MemoryRouter>
    );

    expect(await screen.findByRole('heading', { level: 1, name: 'Rosa Mamani Quispe' })).toBeInTheDocument();
    expect(screen.getByText('Portal del Beneficiario')).toBeInTheDocument();
  });
});

describe('Portal sin datos', () => {
  it('si no puede traer su información muestra «Intentar de nuevo» y no un expediente a medias', async () => {
    auth.value = { user: { role: 'PACIENTE' }, loading: false, logout: vi.fn() };
    vi.spyOn(client, 'get').mockRejectedValue(new AxiosError('Network Error', 'ERR_NETWORK'));
    render(
      <MemoryRouter initialEntries={['/mi-portal']}>
        <MyDocumentsPage />
      </MemoryRouter>
    );

    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo cargar su información');
    expect(screen.getByRole('button', { name: /Intentar de nuevo/ })).toBeInTheDocument();
    expect(screen.queryByText('Expediente Digital')).not.toBeInTheDocument();
  });
});
