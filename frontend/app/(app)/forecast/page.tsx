import { ForecastRunner } from "@/components/forecast/forecast-runner";

export const metadata = {
  title: "Forecast",
};

export default function ForecastPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Forecast</h1>
        <p className="text-sm text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          Generate a 30-hour hourly demand forecast and compare it against the
          last 72 hours of observed load.
        </p>
      </div>
      <ForecastRunner />
    </div>
  );
}