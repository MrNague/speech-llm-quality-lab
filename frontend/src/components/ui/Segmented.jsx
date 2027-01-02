/** One choice among a few. Options are values, or { value, label, disabled }. */
export function Segmented({ label, options, value, onChange }) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((option) => {
        const { value: own, label: text, disabled } = typeof option === "object" ? option : { value: option, label: option };
        return (
          <button key={own} type="button" aria-pressed={own === value} disabled={disabled} onClick={() => onChange(own)}>
            {text}
          </button>
        );
      })}
    </div>
  );
}
