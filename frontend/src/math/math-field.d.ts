// JSX typing for MathLive's `<math-field>` custom element (registered at
// runtime by `import "mathlive"`; see components/MathStepInput.tsx).
import type { DetailedHTMLProps, HTMLAttributes, Ref } from "react";

declare global {
  namespace JSX {
    interface IntrinsicElements {
      "math-field": DetailedHTMLProps<HTMLAttributes<HTMLElement>, HTMLElement> & {
        ref?: Ref<HTMLElement & { value: string }>;
        class?: string;
        "math-virtual-keyboard-policy"?: string;
        "read-only"?: string;
      };
    }
  }
}

export {};
