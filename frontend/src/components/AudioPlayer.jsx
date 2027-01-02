import { useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import { Play, Pause } from "lucide-react";
import { IconButton } from "./ui/IconButton";
import { useDark } from "../lib/theme";

const time = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// The waveform is a canvas: it needs the color values, not the CSS variables.
function colors() {
  const style = getComputedStyle(document.documentElement);
  return { waveColor: style.getPropertyValue("--written"), progressColor: style.getPropertyValue("--spoken") };
}

/** Play button, waveform of the real file, and time. Use key={audioUrl} when the file can change. */
export function AudioPlayer({ audioUrl, height = 56 }) {
  const box = useRef(null);
  const player = useRef(null);
  const dark = useDark();
  const [state, setState] = useState("loading"); // loading, ready, playing, missing
  const [now, setNow] = useState(0);
  const [duration, setDuration] = useState(0);

  useEffect(() => {
    if (!audioUrl) return;
    const wave = WaveSurfer.create({
      container: box.current, url: audioUrl, height, ...colors(),
      barWidth: 3, barGap: 2, barRadius: 2, cursorWidth: 0, normalize: true,
    });
    wave.on("ready", (seconds) => { setDuration(seconds); setState("ready"); });
    wave.on("play", () => setState("playing"));
    wave.on("pause", () => setState("ready"));
    wave.on("timeupdate", setNow);
    wave.on("error", () => setState("missing"));
    player.current = wave;
    return () => wave.destroy();
  }, [audioUrl, height]);

  useEffect(() => { player.current?.setOptions(colors()); }, [dark]);

  if (!audioUrl || state === "missing") return <p className="label">Recording not available</p>;
  const playing = state === "playing";
  return (
    <div className="audio">
      <IconButton
        label={playing ? "Pause recording" : "Play recording"}
        disabled={state === "loading"}
        onClick={() => player.current.playPause()}
      >
        {playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}
      </IconButton>
      <div ref={box} className="wave" aria-hidden="true" />
      <span>{time(now)} / {time(duration)}</span>
    </div>
  );
}
