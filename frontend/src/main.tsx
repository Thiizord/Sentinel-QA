// Ponto de entrada da aplicação React.
//
// A ordem dos provedores importa: o AuthProvider fica acima do App porque o
// BrowserRouter e as páginas consomem o contexto de autenticação.

import React from "react";
import ReactDOM from "react-dom/client";

import { App } from "./App";
import { AuthProvider } from "./lib/auth";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <AuthProvider>
      <App />
    </AuthProvider>
  </React.StrictMode>,
);
