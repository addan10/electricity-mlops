import Link from "next/link";
import { Zap } from "lucide-react";

import { BRAND_NAME, BRAND_TAGLINE } from "@/components/layout/brand";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-dvh grid lg:grid-cols-[1.1fr_1fr] bg-[color:var(--color-neutral-950)] text-[color:var(--color-neutral-100)]">
      {/* Left - branded hero */}
      <section
        className="relative hidden lg:flex flex-col justify-between px-12 py-10 overflow-hidden"
        style={{
          background:
            "radial-gradient(1200px 600px at 20% 20%, rgba(16,185,129,0.18), transparent 60%)," +
            "linear-gradient(135deg, #0a0a0a 0%, #0f172a 50%, #0a0a0a 100%)",
        }}
      >
        {/* watermark */}
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none opacity-[0.07]">
          <Zap className="h-[560px] w-[560px]" strokeWidth={1.1} />
        </div>

        <div className="relative z-10">
          <Link href="/" className="inline-flex items-center gap-2.5 group">
            <span className="inline-flex items-center justify-center w-10 h-10 rounded-md bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)]">
              <Zap className="h-5 w-5" />
            </span>
            <span className="text-sm font-semibold text-white tracking-wide">
              {BRAND_NAME}
            </span>
          </Link>
        </div>

        <div className="relative z-10 max-w-lg">
          <h1 className="text-4xl xl:text-5xl font-bold tracking-tight leading-tight text-white">
            Forecast every hour.
            <br />
            Schedule every genset.
          </h1>
          <p className="mt-6 text-lg text-[color:var(--color-neutral-400)]">
            {BRAND_TAGLINE}
          </p>
        </div>

        <div className="relative z-10 text-xs text-[color:var(--color-neutral-500)]">
          <p>
            Trained on US EIA Balancing-Authority data &middot; pitched for
            Pakistani private operators.
          </p>
        </div>
      </section>

      {/* Right - form card */}
      <section className="flex items-center justify-center p-6 sm:p-10 bg-[color:var(--color-neutral-50)] dark:bg-[color:var(--color-neutral-950)]">
        <div className="w-full max-w-sm">
          <div className="lg:hidden mb-6 flex items-center gap-2.5">
            <span className="inline-flex items-center justify-center w-9 h-9 rounded-md bg-[color:var(--color-success-500)]/15 text-[color:var(--color-success-500)]">
              <Zap className="h-5 w-5" />
            </span>
            <span className="text-sm font-semibold">{BRAND_NAME}</span>
          </div>
          {children}
        </div>
      </section>
    </div>
  );
}