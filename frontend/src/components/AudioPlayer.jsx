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

/** Play button, waveform of the real file, and time. Another file starts a new player. */
export function AudioPlayer(props) {
  return <Player key={props.audioUrl} {...props} />;
}

function Player({ audioUrl, height = 56 }) {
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
  const move = (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step || state === "loading") return;
    event.preventDefault();
    player.current.setTime(Math.min(duration, Math.max(0, now + step)));
  };
  return (
    <div className="audio">
      <IconButton
        label={playing ? "Pause recording" : "Play recording"}
        disabled={state === "loading"}
        onClick={() => player.current.playPause()}
      >
        {playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}
      </IconButton>
      <div
        ref={box} className="wave" role="slider" tabIndex={0} aria-label="Position in the recording" onKeyDown={move}
        aria-valuemin={0} aria-valuemax={Math.round(duration)} aria-valuenow={Math.round(now)} aria-valuetext={time(now)}
      />
      <span>{time(now)} / {time(duration)}</span>
    </div>
  );
}
