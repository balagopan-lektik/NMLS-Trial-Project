import * as CollapsiblePrimitive from "@radix-ui/react-collapsible";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export const Collapsible = CollapsiblePrimitive.Root;

export function CollapsibleTrigger({ className, children, ...props }) {
  return (
    <CollapsiblePrimitive.Trigger
      className={cn(
        "group flex w-full items-center justify-between gap-2 text-left text-sm font-semibold text-primary cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md",
        className,
      )}
      {...props}
    >
      {children ? <span>{children}</span> : null}
      <ChevronDown
        aria-hidden="true"
        className="ml-auto h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-200 group-data-[state=open]:rotate-180"
      />
    </CollapsiblePrimitive.Trigger>
  );
}

export function CollapsibleContent({ className, ...props }) {
  return (
    <CollapsiblePrimitive.Content className={cn(className)} {...props} />
  );
}
