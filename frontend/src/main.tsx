import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

// Self-hosted variable fonts: no requests to third-party font CDNs (GDPR).
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";

import App from "./App";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
