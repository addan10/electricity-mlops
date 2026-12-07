export function Footer() {
  return (
    <footer className="mt-auto border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] px-6 py-8 text-sm">
      <div className="mx-auto max-w-6xl flex flex-col sm:flex-row items-center justify-between gap-2 text-[color:var(--color-neutral-500)]">
        <p>FYP &middot; Demand forecasting for private electricity operators</p>
        <p>
          Trained on US EIA data &middot; pitched for Pakistani housing societies &middot;{" "}
          weather is historical climatology, not a forecast.
        </p>
      </div>
    </footer>
  );
}