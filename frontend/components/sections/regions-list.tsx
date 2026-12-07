import { listRegions } from "@/lib/api";
import type { Region } from "@/lib/types";

export async function RegionsList() {
  let regions: Region[] = [];
  let errorMessage: string | null = null;

  try {
    const data = await listRegions();
    regions = data.items;
  } catch (e) {
    errorMessage = e instanceof Error ? e.message : "Failed to load regions.";
  }

  return (
    <section className="w-full px-6 py-16 border-t border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
      <div className="mx-auto max-w-6xl">
        <div className="flex items-end justify-between mb-8">
          <h2 className="text-2xl font-semibold">Training regions</h2>
          <p className="text-sm text-[color:var(--color-neutral-500)] max-w-sm text-right">
            US EIA Balancing-Authority data used to train the model.
            The product pitch is for Pakistani private operators.
          </p>
        </div>

        {errorMessage && (
          <div className="rounded-md border border-[color:var(--color-danger-500)]/40 bg-[color:var(--color-danger-500)]/5 px-4 py-3 text-sm">
            <p className="font-medium">Could not reach the backend.</p>
            <p className="text-[color:var(--color-neutral-600)] mt-1">
              {errorMessage}
            </p>
            <p className="text-[color:var(--color-neutral-600)] mt-2 text-xs">
              Start it with <code className="font-mono">uvicorn backend.app.main:app --reload</code>.
            </p>
          </div>
        )}

        {!errorMessage && regions.length === 0 && (
          <p className="text-sm text-[color:var(--color-neutral-500)]">No regions configured.</p>
        )}

        {!errorMessage && regions.length > 0 && (
          <div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
            {regions.map((r) => (
              <RegionCard key={r.id} region={r} />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function RegionCard({ region }: { region: Region }) {
  const ready = region.has_data && region.has_model;
  return (
    <article
      className="rounded-lg border border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)] p-5 transition-colors hover:bg-[color:var(--color-neutral-50)] dark:hover:bg-[color:var(--color-neutral-900)]"
    >
      <div className="flex items-start justify-between">
        <h3 className="font-semibold">{region.name}</h3>
        <StatusPill ready={ready} />
      </div>
      <dl className="mt-3 text-sm space-y-1 text-[color:var(--color-neutral-600)] dark:text-[color:var(--color-neutral-400)]">
        <Row k="Timezone" v={region.timezone} />
        <Row k="Data" v={region.has_data ? "available" : "not yet"} />
        <Row k="Model" v={region.has_model ? "available" : "not yet"} />
        {region.model_version && <Row k="Version" v={region.model_version} mono />}
      </dl>
    </article>
  );
}

function Row({ k, v, mono }: { k: string; v: string; mono?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-xs uppercase tracking-wide text-[color:var(--color-neutral-500)]">
        {k}
      </dt>
      <dd className={mono ? "font-mono text-xs truncate" : "text-right"}>{v}</dd>
    </div>
  );
}

function StatusPill({ ready }: { ready: boolean }) {
  const color = ready
    ? "bg-[color:var(--color-success-500)]/10 text-[color:var(--color-success-500)]"
    : "bg-[color:var(--color-neutral-200)]/70 text-[color:var(--color-neutral-600)] dark:bg-[color:var(--color-neutral-800)] dark:text-[color:var(--color-neutral-400)]";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${color}`}
    >
      {ready ? "ready" : "coming"}
    </span>
  );
}