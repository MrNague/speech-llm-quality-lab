import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { Menu, Moon, Sun } from "lucide-react";
import { cn } from "../../lib/cn";
import { toggleTheme, useDark } from "../../lib/theme";
import { IconButton } from "../ui/IconButton";
import { SampleLabel } from "../ui/SampleLabel";

// Regression, Reports and Configuration are paused: see docs/design/README.md.
const pages = [
  ["/", "Overview"],
  ["/data-quality", "Data Quality"],
  ["/asr-analysis", "ASR Analysis"],
  ["/end-to-end", "End-to-End"],
  ["/llm-review", "LLM Review"],
];

// These pages still show invented values (T15). The others label their own sample data.
const invented = ["/data-quality", "/asr-analysis", "/components"];

export function TopNav() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const dark = useDark();

  return (
    <header className="site-header">
      <a href="#main" className="button skip">Skip to content</a>
      <div className="brand">
        <svg viewBox="0 0 46 46" aria-hidden="true">
          <rect width="46" height="46" rx="10" fill="#154ef2" />
          <path d="M11 19v8M17 14v18M23 9v28M29 16v14M35 20v6" stroke="#fff" strokeWidth="3.2" strokeLinecap="round" />
        </svg>
        Speech &amp; LLM Quality Lab
      </div>
      <nav id="nav" aria-label="Main" className={cn("site-nav", open && "open")}>
        {pages.map(([to, label]) => (
          <NavLink key={to} to={to} end onClick={() => setOpen(false)}>{label}</NavLink>
        ))}
      </nav>
      <div className="tools">
        {invented.includes(pathname) && <SampleLabel />}
        <IconButton label={dark ? "Use light mode" : "Use dark mode"} onClick={toggleTheme}>
          {dark ? <Sun /> : <Moon fill="currentColor" />}
        </IconButton>
        <IconButton label="Menu" className="menu-button" aria-expanded={open} aria-controls="nav" onClick={() => setOpen(!open)}>
          <Menu />
        </IconButton>
      </div>
    </header>
  );
}
