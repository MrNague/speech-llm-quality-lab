import { useState } from "react";
import { Card, CardHeader } from "../components/ui/Card";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Checkbox } from "../components/ui/Checkbox";
import { AudioPlayer } from "../components/AudioPlayer";
import { examples } from "../mocks/dataQualityExamples";

export default function DataQuality() {
  const [selectedId, setSelectedId] = useState(examples[0].id);
  const selected = examples.find((e) => e.id === selectedId);

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Data Quality</h1>
          <p className="label">
            Review and prepare development examples for speech and LLM evaluation.
          </p>
        </div>
        <Button variant="secondary">Design sample data</Button>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title={`Development examples (${examples.length})`}
            action={<Button>+ Add example</Button>}
          />
          <div className="overflow-x-auto">
          <table>
            <thead>
              <tr className="border-b border-line label">
                <th className="py-2"><Checkbox aria-label="Select all" /></th>
                <th>ID</th>
                <th>Category</th>
                <th>Reference (short preview)</th>
                <th>Validation</th>
                <th>Reviewer</th>
                <th>Ref. rev.</th>
              </tr>
            </thead>
            <tbody>
              {examples.map((ex) => (
                <tr
                  key={ex.id}
                  onClick={() => setSelectedId(ex.id)}
                  aria-selected={ex.id === selectedId}
                  className={`cursor-pointer border-b border-line hover:bg-page ${
                    ex.id === selectedId ? "bg-on" : ""
                  }`}
                >
                  <td className="py-2"><Checkbox checked={ex.id === selectedId} readOnly tabIndex={-1} aria-hidden="true" /></td>
                  <td className="font-medium"><button type="button" aria-current={ex.id === selectedId || undefined} onClick={() => setSelectedId(ex.id)}>{ex.id}</button></td>
                  <td><Badge variant="info">{ex.category}</Badge></td>
                  <td className="max-w-[220px] truncate text-mute">{ex.reference}</td>
                  <td><Badge variant="warning">{ex.validation}</Badge></td>
                  <td className="text-mute">{ex.reviewer}</td>
                  <td className="text-mute">{ex.refRev}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </Card>

        <Card>
          <CardHeader title="Example details" subtitle={selected.id} />
          
          <p className="mb-1 font-medium text-mute">Audio file</p>
          <AudioPlayer key={`audio-${selected.id}`} audioUrl={`/audio/${selected.audio}`} />

          <p className="mb-1 mt-4 font-medium text-mute">Reference text (French)</p>
          <textarea
            key={`text-${selected.id}`}
            aria-label="Reference text (French)"
            rows={3}
            defaultValue={selected.reference}
          />

          <label className="mt-2 flex items-center gap-2 label">
            <Checkbox /> Second listener review completed
          </label>

          <Button className="mt-4 w-full justify-center">Save reference revision</Button>
        </Card>
      </div>
    </div>
  );
}
