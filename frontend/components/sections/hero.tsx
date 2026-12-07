export function Hero() {
  return (
    <section className="w-full px-6 py-24 sm:py-32">
      <div className="mx-auto max-w-4xl text-center">
        <p className="text-xs font-semibold tracking-widest uppercase text-[color:var(--color-brand-600)]">
          Private electricity operators &middot; IBM Granite TTM &middot; 30-hour horizon
        </p>
        <h1 className="mt-4 text-4xl sm:text-5xl font-bold tracking-tight text-balance">
          Electricity demand forecasting for private operators
        </h1>
        <p className="mt-6 max-w-2xl mx-auto text-lg text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
          A deep-learning platform built for Pakistani private electricity
          providers &mdash; housing societies, campuses, industrial estates &mdash;
          to forecast hourly demand and plan generation. Validated on US EIA
          Balancing-Authority data because comparable operator-level Pakistani
          data was not accessible during development.{" "}
          <span className="font-semibold">
            Columbus validation: ~2% mean absolute percentage error at 1 hour.
          </span>
        </p>
      </div>
    </section>
  );
}