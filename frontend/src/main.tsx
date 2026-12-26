import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "./App";
import "./styles.css";
import "./appearance.css";

const root = document.getElementById("root");

if (root === null) {
  throw new Error("找不到前端根节点。");
}

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
