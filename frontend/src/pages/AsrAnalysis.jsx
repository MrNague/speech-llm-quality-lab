import { useState } from "react";
import { Card, CardHeader } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { AudioPlayer } from "../components/AudioPlayer";
import { DiffText } from "../components/DiffText";
import { asrSample } from "../mocks/asrAnalysisSample";

export default function AsrAnalysis() {
  const [severity, setSeverity] = useState("critical");

  return (
    <div className="stack">
      <h1>ASR Analysis</h1>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader title="Audio & Transcription" subtitle={asrSample.audio} />
          <AudioPlayer audioUrl={`/audio/${asrSample.audio}`} />
        </Card>

        <Card>
          <CardHeader title="Model & Run Settings" />
          <select className="mb-2 w-full">
            <option>whisper-large-v3 (local)</option>
          </select>
          <Button className="w-full justify-center">▶ Run ASR</Button>
        </Card>

        <Card>
          <CardHeader title="Metrics" />
          <div className="flex gap-6">
            <div>
              <p className="text-2xl font-semibold">{asrSample.wer}%</p>
              <p className="label">WER</p>
            </div>
            <div>
              <p className="text-2xl font-semibold text-mute">Not available</p>
              <p className="label">CER</p>
            </div>
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader title="Reference Transcript" />
          <p>{asrSample.reference}</p>
        </Card>

        <Card>
          <CardHeader title="ASR Prediction" />
          <p>{asrSample.prediction}</p>
        </Card>

        <Card>
          <CardHeader title="Word Comparison" />
          <DiffText reference={asrSample.reference} prediction={asrSample.prediction} />
        </Card>
      </div>

      <Card>
        <CardHeader title="Reviewer Assessment" />
        <div className="flex gap-4">
          {["no-error", "minor", "major", "critical"].map((v) => (
            <label key={v} className="flex items-center gap-1.5">
              <input
                type="radio"
                name="severity"
                checked={severity === v}
                onChange={() => setSeverity(v)}
              />
              {v}
            </label>
          ))}
        </div>
        <Button className="mt-4">Save Review</Button>
      </Card>
    </div>
  );
}
