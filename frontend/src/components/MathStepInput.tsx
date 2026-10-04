// The Classes 6-12 step input (ARCHITECTURE.md D87): a MathLive
// `<math-field>` — a visual math editor with an on-screen keyboard — instead
// of a free-text box, so a student builds fractions, powers and roots
// structurally and the backend receives an unambiguous MathJSON tree
// (restoring D12's "never parse free-text math" for these grades). Enter
// commits the line, exactly like the Class 5 text box (D41's "verify when I
// move to the next step").
//
// MathLive registers the custom element as a side effect of importing it;
// that import is deferred to mount so test environments and Class 5
// sessions never load it. Because React renders `<math-field>` BEFORE the
// element is upgraded, this component never writes `field.value` until the
// element is defined: a pre-upgrade write creates an own property that
// permanently shadows MathLive's `value` accessor (found live in a real
// browser — every read returned "" while the editor showed the typed
// maths, D96). Reads and writes go through `getValue()`/`setValue()`.

import { useEffect, useRef } from "react";
import { EXTRA_SHORTCUTS, KEYBOARD_LAYOUTS } from "../math/keyboard";

interface MathFieldElementLike extends HTMLElement {
  value: string;
  getValue?: (format?: string) => string;
  setValue?: (value: string) => void;
}

interface MathStepInputProps {
  value: string;
  onChange: (latex: string) => void;
  onCommit: () => void;
  disabled: boolean;
  ariaLabel: string;
}

let configured = false;

async function loadMathLive(): Promise<void> {
  const mathlive = (await import("mathlive")) as {
    MathfieldElement?: { fontsDirectory: string | null; soundsDirectory: string | null };
  };
  if (!configured && mathlive.MathfieldElement) {
    // Fonts are copied to /mathlive/fonts by scripts/copy-mathlive-assets.mjs
    // (served locally — no CDN fetch from a child's device); keypress
    // sounds are off.
    mathlive.MathfieldElement.fontsDirectory = "/mathlive/fonts";
    mathlive.MathfieldElement.soundsDirectory = null;
    // Trig, degrees, angles, Greek: what a Class 6-12 student can type (D97).
    const keyboard = (window as unknown as { mathVirtualKeyboard?: { layouts: unknown } })
      .mathVirtualKeyboard;
    if (keyboard) keyboard.layouts = KEYBOARD_LAYOUTS;
    configured = true;
  }
}

function addShortcuts(field: MathFieldElementLike): void {
  const withShortcuts = field as MathFieldElementLike & { inlineShortcuts?: Record<string, unknown> };
  if (withShortcuts.inlineShortcuts) {
    withShortcuts.inlineShortcuts = { ...withShortcuts.inlineShortcuts, ...EXTRA_SHORTCUTS };
  }
}

function readLatex(field: MathFieldElementLike): string {
  if (typeof field.getValue === "function") return field.getValue("latex");
  return field.value ?? "";
}

function writeLatex(field: MathFieldElementLike, latex: string): void {
  if (typeof field.setValue === "function") {
    if (field.getValue?.("latex") !== latex) field.setValue(latex);
  } else if (customElements.get("math-field") === undefined && "value" in field) {
    // Test environments (no MathLive): keep the plain property in sync.
    field.value = latex;
  }
}

export function MathStepInput({ value, onChange, onCommit, disabled, ariaLabel }: MathStepInputProps) {
  const ref = useRef<MathFieldElementLike | null>(null);
  const onChangeRef = useRef(onChange);
  const onCommitRef = useRef(onCommit);
  onChangeRef.current = onChange;
  onCommitRef.current = onCommit;

  useEffect(() => {
    void loadMathLive()
      .then(() => customElements.whenDefined("math-field"))
      .then(() => {
        if (ref.current) addShortcuts(ref.current);
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    const field = ref.current;
    if (!field) return;
    const handleInput = () => onChangeRef.current(readLatex(field));
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Enter") {
        event.preventDefault();
        onChangeRef.current(readLatex(field));
        onCommitRef.current();
      }
    };
    // Capture phase: MathLive handles keys inside its shadow DOM and
    // consumes Enter there, so a bubbling listener on the host never sees
    // it (found live, D96). Capturing on the host runs first.
    field.addEventListener("input", handleInput);
    field.addEventListener("keydown", handleKey, { capture: true });
    return () => {
      field.removeEventListener("input", handleInput);
      field.removeEventListener("keydown", handleKey, { capture: true });
    };
  }, []);

  // Keep the editor in sync when the parent clears it after a line locks.
  useEffect(() => {
    const field = ref.current;
    if (field && readLatex(field) !== value) writeLatex(field, value);
  }, [value]);

  return (
    <math-field
      ref={ref}
      aria-label={ariaLabel}
      class="math-step-input"
      math-virtual-keyboard-policy="auto"
      {...(disabled ? { "read-only": "" } : {})}
    />
  );
}
