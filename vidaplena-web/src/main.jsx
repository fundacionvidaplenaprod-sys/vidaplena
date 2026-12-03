import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import './index.css';
import { initInstallPrompt } from './utils/installPrompt';

// Chrome (Android) avisa que la app se puede instalar apenas carga la página; se guarda para el botón «Instalar».
initInstallPrompt();

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      {/* La sesión (AuthProvider) la pone App: una sola vez, así se revisa y renueva una sola vez al abrir. */}
      <App />
    </BrowserRouter>
  </React.StrictMode>,
);