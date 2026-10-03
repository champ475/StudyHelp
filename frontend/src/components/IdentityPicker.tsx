import { useState } from "react";

interface IdentityPickerProps {
  onCreate: (displayName: string, grade: number) => void;
  isCreating: boolean;
}

const GRADES = [5, 6, 7, 8, 9, 10, 11, 12];

// Dev-mode only (ARCHITECTURE.md D18) — a local name picker for testing
// the pipeline, not a real account/consent flow. Real student data
// collection is gated on DPDP legal review; this must never be pointed at
// actual children.
export function IdentityPicker({ onCreate, isCreating }: IdentityPickerProps) {
  const [name, setName] = useState("");
  // The student's class (ARCHITECTURE.md D93) — sets the tutor's tone and
  // reading level (D89) and which class's chapters the catalog opens on.
  const [grade, setGrade] = useState(5);

  return (
    <div className="identity-picker">
      <span className="identity-picker-icon" aria-hidden="true">
        👋
      </span>
      <h2>Who&apos;s solving today?</h2>
      <p className="identity-picker-sub">Pick a name to start your math session.</p>
      <p className="dev-mode-notice">
        Dev mode only — a local name picker for testing, not a real account or consent flow.
      </p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (name.trim()) onCreate(name.trim(), grade);
        }}
      >
        <input
          type="text"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Type a name"
          aria-label="Your name"
        />
        <label className="grade-picker">
          Class
          <select
            value={grade}
            onChange={(event) => setGrade(Number(event.target.value))}
            aria-label="Your class"
          >
            {GRADES.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={!name.trim() || isCreating}>
          {isCreating ? "Starting…" : "Start"}
        </button>
      </form>
    </div>
  );
}
