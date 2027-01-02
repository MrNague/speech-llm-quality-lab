import { useId } from "react";

/** Tabs and the panel of the chosen one. The arrow keys move between tabs. */
export function Tabs({ label, options, value, onChange, children }) {
  const id = useId();

  const move = (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = (options.indexOf(value) + step + options.length) % options.length;
    onChange(options[next]);
    event.currentTarget.children[next].focus();
  };

  return (
    <>
      <div className="tabs" role="tablist" aria-label={label} onKeyDown={move}>
        {options.map((option, i) => (
          <button
            key={option} type="button" role="tab" id={`${id}-${i}`} aria-controls={`${id}-panel`}
            aria-selected={option === value} tabIndex={option === value ? 0 : -1} onClick={() => onChange(option)}
          >
            {option}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${options.indexOf(value)}`}>{children}</div>
    </>
  );
}
