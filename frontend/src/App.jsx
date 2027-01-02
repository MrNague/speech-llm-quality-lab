import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Routes, Route } from "react-router-dom";
import { TopNav } from "./components/layout/TopNav";
import DataQuality from "./pages/DataQuality";
import AsrAnalysis from "./pages/AsrAnalysis";
import EndToEnd from "./pages/EndToEnd";
import LlmReview from "./pages/LlmReview";
import Overview from "./pages/Overview";

// Every shared component on one page, for developers only: not part of the build.
const Components = import.meta.env.DEV ? lazy(() => import("./pages/Components")) : null;

export default function App() {
  return (
    <BrowserRouter>
      <TopNav />
      <main id="main" className="page" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/data-quality" element={<DataQuality />} />
          <Route path="/asr-analysis" element={<AsrAnalysis />} />
          <Route path="/end-to-end" element={<EndToEnd />} />
          <Route path="/llm-review" element={<LlmReview />} />
          {Components && <Route path="/components" element={<Suspense><Components /></Suspense>} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}
