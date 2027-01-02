import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Routes, Route } from "react-router-dom";
import { TopNav } from "./components/layout/TopNav";
import { Card } from "./components/ui/Card";
import DataQuality from "./pages/DataQuality";
import AsrAnalysis from "./pages/AsrAnalysis";
import LlmReview from "./pages/LlmReview";

// Every shared component on one page, for developers only: not part of the build.
const Components = import.meta.env.DEV ? lazy(() => import("./pages/Components")) : null;

function InDevelopment({ title }) {
  return (
    <>
      <div className="page-head"><h1>{title}</h1></div>
      <Card><p>Page in development</p></Card>
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <TopNav />
      <main id="main" className="page" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<InDevelopment title="Overview" />} />
          <Route path="/data-quality" element={<DataQuality />} />
          <Route path="/asr-analysis" element={<AsrAnalysis />} />
          <Route path="/end-to-end" element={<InDevelopment title="End-to-End" />} />
          <Route path="/llm-review" element={<LlmReview />} />
          {Components && <Route path="/components" element={<Suspense><Components /></Suspense>} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}
