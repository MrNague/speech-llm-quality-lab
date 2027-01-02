import { useState } from "react";
import { AudioPlayer } from "../components/AudioPlayer";
import { DiffText } from "../components/DiffText";
import { PassageRow } from "../components/PassageRow";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Mark } from "../components/ui/Mark";
import { Segmented } from "../components/ui/Segmented";

export default function Components() {
  const [method, setMethod] = useState("Hybrid");
  const [score, setScore] = useState(null);
  const [tab, setTab] = useState("Questions");

  return (
    <>
      <div className="page-head">
        <h1>Components</h1>
        <Segmented label="Retrieval method" options={["BM25", "Dense", "Hybrid"]} value={method} onChange={setMethod} />
      </div>
      <div className="stack">
        <Card><CardHeader title="Recording" subtitle="lesmis_0001.wav" /><AudioPlayer audioUrl="/audio/lesmis_0001.wav" /></Card>
        <div className="pair">
          <Card tone="written">
            <h2 className="text-written-text">Written question</h2>
            <p className="quote">Un CDD de <Mark>six</Mark> mois commence le 1er janvier.</p>
          </Card>
          <Card tone="spoken">
            <h2 className="text-spoken-text">Transcribed question</h2>
            <p className="quote">Un CDD de <Mark tone="spoken">dix</Mark> mois commence le 1er janvier.</p>
          </Card>
        </div>
        <div className="split">
          <Card>
            <CardHeader title="Word alignment" action={<span className="label">1 substitution</span>} />
            <div className="alignment" style={{ "--words": 5 }}>
              <span className="label">Reference</span><span>Un</span><span>CDD</span><span>de</span><Mark>six</Mark><span>mois</span>
              <span className="label">Transcript</span><span>Un</span><span>CDD</span><span>de</span><Mark tone="spoken">dix</Mark><span>mois</span>
            </div>
            <div className="my-5"><DiffText reference="Un CDD de six mois" prediction="Un CDD de dix mois" /></div>
            <div className="kinds"><b className="text-spoken-text">↔ Substitution: 1</b><span>+ Insertion: 0</span><span>− Deletion: 0</span></div>
          </Card>
          <Card>
            <h2>Metrics</h2>
            <div className="numbers my-4">
              <div><span className="label">WER</span><b>8.3%</b></div>
              <div><span className="label">CER</span><b>2.2%</b></div>
            </div>
            <p className="note">Duration changed from 6 to 10 months.</p>
          </Card>
        </div>
        <Card>
          <div className="tabs" role="tablist" aria-label="Data">
            {["Documents", "Questions", "Recordings"].map((name) => (
              <button key={name} role="tab" aria-selected={name === tab} onClick={() => setTab(name)}>{name}</button>
            ))}
          </div>
          <div className="filters">
            <input type="search" aria-label="Search" placeholder="Search" />
            <select aria-label="Validation"><option>Validation</option></select>
          </div>
          <PassageRow rank={1} source="Guide CDD · § 1" score="0.96">Janvier à juin inclus : six mois.</PassageRow>
          <PassageRow rank={2} source="Guide CDD · § 2">Janvier à octobre inclus : dix mois.</PassageRow>
          <div className="criterion">
            <h3>Correctness</h3>
            <Segmented label="Correctness" options={[0, 1, 2]} value={score} onChange={setScore} />
          </div>
          <dl className="facts">
            <div><dt>Validation</dt><dd><Badge variant="success">Valid</Badge></dd></div>
            <div><dt>Review</dt><dd><Badge variant="warning">Pending</Badge></dd></div>
          </dl>
          <label htmlFor="notes">Notes</label>
          <textarea id="notes" placeholder="Why this score?" />
          <div className="mt-5 flex gap-4"><Button>Save review</Button><Button variant="secondary">Next case</Button><Button disabled>Disabled</Button></div>
        </Card>
      </div>
    </>
  );
}
