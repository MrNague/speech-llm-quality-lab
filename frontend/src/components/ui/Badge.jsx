import { cn } from "../../lib/cn";

const variants = {
  default: "",
  info: "text-written-text",
  success: "text-good",
  warning: "text-spoken-text",
  danger: "text-spoken-text",
};

export function Badge({ variant = "default", className, children }) {
  return <span className={cn("badge", variants[variant], className)}>{children}</span>;
}
