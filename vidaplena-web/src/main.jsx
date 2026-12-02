import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { AuthProvider } from './context/AuthContext'; // <--- IMPORTANTE: Importar esto
import './index.css';
import { initInstallPrompt } from './utils/installPrompt';

// Chrome (Android) avisa que la app se puede instalar apenas carga la página; se guarda para el botón «Instalar».
initInstallPrompt();

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      {/* ENVUELVE LA APP AQUÍ para que el Login tenga acceso al contexto */}
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);