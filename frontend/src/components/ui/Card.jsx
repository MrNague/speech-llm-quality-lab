import { cn } from "../../lib/cn";

/** tone="written" or tone="spoken" adds the colored side. */
export function Card({ tone, className, children }) {
  return <section className={cn("card", tone && `card-${tone}`, className)}>{children}</section>;
}

export function CardHeader({ title, subtitle, action }) {
  return (
    <div className="between mb-4">
      <h2>{title}</h2>
      {subtitle && <span className="mono">{subtitle}</span>}
      {action}
    </div>
  );
}
