import { ConsumptionAnalysis } from "@/components/historical/consumption-analysis";

export const metadata = {
  title: "Consumption Analysis",
};

export default function HistoricalPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Consumption Analysis</h1>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Power draw on the grid in megawatts &mdash; peak, typical, by time of
          day and against last year.
        </p>
      </div>
      <ConsumptionAnalysis />
    </div>
  );
}
