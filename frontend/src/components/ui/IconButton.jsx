import { cn } from "../../lib/cn";

/** A square button with only an icon. `label` is required: screen readers say it. */
export function IconButton({ label, className, ...props }) {
  return <button type="button" aria-label={label} title={label} className={cn("icon-button", className)} {...props} />;
}
