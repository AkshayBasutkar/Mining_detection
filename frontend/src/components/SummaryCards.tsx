interface SummaryCardsProps {
  stats?: Record<string, number>;
}

const labels: Record<string, string> = {
  total_polygons: "Detected Areas",
  legal_count: "Legal Zones",
  mixed_count: "Mixed Zones",
  illegal_count: "Illegal Zones",
  total_area_ha: "Total Area (ha)",
  compliance_rate: "Compliance (%)",
  violation_rate: "Violation (%)",
};

export function SummaryCards({ stats }: SummaryCardsProps) {
  if (!stats) {
    return (
      <section className="summary-cards">
        <p>Summary will appear after analysis completes.</p>
      </section>
    );
  }

  return (
    <section className="summary-cards">
      {Object.entries(stats)
        .filter(([key]) => labels[key]) // Only show known metrics
        .map(([key, value]) => (
          <article key={key} className="summary-card">
            <h4>{labels[key] ?? key}</h4>
            <p>
              {typeof value === "number"
                ? Number.isInteger(value)
                  ? value.toString()
                  : value.toFixed(2)
                : value}
            </p>
          </article>
        ))}
    </section>
  );
}


