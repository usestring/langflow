import { forwardRef, type SVGProps } from "react";
import StringMark from "./StringMark";

type StringIconProps = SVGProps<SVGSVGElement> & {
  isDark?: boolean;
};

// String uses the same blue gradient mark on light and dark backgrounds, so one
// drawing serves both themes and isDark is accepted but not needed.
export const StringIcon = forwardRef<SVGSVGElement, StringIconProps>(
  ({ isDark: _isDark, ...props }, ref) => <StringMark ref={ref} {...props} />,
);
