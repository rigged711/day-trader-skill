import { Component, type ReactNode, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./index.css";

class Guard extends Component<{ children: ReactNode }, { broke: boolean }> {
  state = { broke: false };
  static getDerivedStateFromError() { return { broke: true }; }
  render() {
    return this.state.broke ? <main className="grid min-h-dvh place-items-center px-6 text-center"><div><p className="font-display text-lg font-bold">This page hit a problem</p><p className="mt-1 text-sm text-soft">The bot isn't affected. PAPER trading only.</p><button onClick={() => window.location.reload()} className="mt-4 min-h-12 rounded-2xl bg-foam px-6 font-bold text-navy">Reload the page</button></div></main> : this.props.children;
  }
}

createRoot(document.getElementById("root")!).render(<StrictMode><Guard><App /></Guard></StrictMode>);
