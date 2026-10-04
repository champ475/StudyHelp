import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { getDiagramRenderer } from ".";
import { SpecRenderer } from "./SpecRenderer";

function draw(spec: unknown) {
  return render(<>{SpecRenderer({ given: { diagram_spec: spec } })}</>);
}

describe("SpecRenderer (ARCHITECTURE.md D96)", () => {
  it("draws a number line with labelled points", () => {
    draw({ type: "number_line", min: -3, max: 3, points: [{ value: -2, label: "A" }] });
    expect(screen.getByRole("img", { name: "Number line" })).toBeInTheDocument();
    expect(screen.getByText("A")).toBeInTheDocument();
  });

  it("draws a coordinate plane from precomputed points (no maths evaluated client-side)", () => {
    draw({
      type: "coordinate_plane",
      xmin: -5,
      xmax: 5,
      ymin: -5,
      ymax: 5,
      points: [{ x: 1, y: 2, label: "P(1, 2)" }],
      curves: [{ points: [[-2, 4], [0, 0], [2, 4]] }],
    });
    expect(screen.getByRole("img", { name: "Coordinate plane" })).toBeInTheDocument();
    expect(screen.getByText("P(1, 2)")).toBeInTheDocument();
  });

  it("draws polygons, circles and bar charts", () => {
    draw({
      type: "polygon",
      vertices: [
        { x: 0, y: 0, label: "A" },
        { x: 4, y: 0, label: "B" },
        { x: 0, y: 3, label: "C" },
      ],
      side_labels: ["4 cm", null, "3 cm"],
    });
    expect(screen.getByText("4 cm")).toBeInTheDocument();
    draw({ type: "circle", center_label: "O", radius_label: "r" });
    expect(screen.getByRole("img", { name: "Circle" })).toBeInTheDocument();
    draw({ type: "bar_chart", bars: [{ label: "Mon", value: 3 }] });
    expect(screen.getByText("Mon")).toBeInTheDocument();
  });

  it("draws a proof figure: labelled points, segments, circles (D102)", () => {
    draw({
      type: "figure",
      points: [
        { label: "O", x: 0, y: 0 },
        { label: "A", x: 3, y: 0 },
        { label: "B", x: 0, y: 3 },
      ],
      segments: [["A", "B"], ["O", "A"]],
      circles: [{ center: "O", through: "A" }],
    });
    expect(screen.getByRole("img", { name: "Figure" })).toBeInTheDocument();
    expect(screen.getByText("B")).toBeInTheDocument();
    expect(SpecRenderer({ given: { diagram_spec: { type: "figure", points: [] } } })).toBeNull();
  });

  it("renders nothing for a missing or malformed spec", () => {
    expect(SpecRenderer({ given: {} })).toBeNull();
    expect(SpecRenderer({ given: { diagram_spec: { type: "polygon", vertices: [] } } })).toBeNull();
    expect(SpecRenderer({ given: { diagram_spec: { type: "teapot" } } })).toBeNull();
  });

  it("is chosen over the topic registry whenever a spec is present", () => {
    expect(getDiagramRenderer("c09.coordinates", { diagram_spec: { type: "circle" } })).toBe(SpecRenderer);
    expect(getDiagramRenderer("c09.coordinates", {})).toBeUndefined();
    expect(getDiagramRenderer("fractions_addition", {})).not.toBe(SpecRenderer);
  });
});
