import { cn } from "../../lib/cn";

/** Variants: primary, secondary. With `as={Link}` it looks the same but navigates. */
export function Button({ as: Tag = "button", variant = "primary", className, ...props }) {
  return <Tag className={cn("button", variant !== "primary" && "button-secondary", className)} {...props} />;
}
