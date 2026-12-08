"use client";

import Link from "next/link";

import { mailtoHref } from "./contact-info";
import { BRAND_NAME } from "@/components/layout/brand";

export function LandingNav() {
  return (
    <div className="fixed top-0 inset-x-0 z-40 backdrop-blur-md bg-[color:light-dark(rgba(255,255,255,0.65),rgba(10,10,10,0.55))] border-b border-[color:var(--color-neutral-200)] dark:border-[color:var(--color-neutral-800)]">
      <nav className="mx-auto max-w-7xl flex items-center justify-between px-6 py-3">
        <Link href="/" className="font-semibold tracking-tight">
          {BRAND_NAME}
        </Link>
        <div className="flex items-center gap-2 sm:gap-4 text-sm">
          <Link
            href="/login"
            className="text-[color:var(--color-neutral-600)] hover:text-[color:var(--color-neutral-900)] dark:text-[color:var(--color-neutral-400)] dark:hover:text-[color:var(--color-neutral-100)] px-3 py-1.5 rounded-md transition-colors"
          >
            Sign in
          </Link>
          <a
            href={mailtoHref()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[color:var(--color-brand-600)] hover:bg-[color:var(--color-brand-700)] text-white text-sm font-medium px-3.5 py-1.5 transition-colors"
          >
            Request a Pilot
            <span aria-hidden>â†’</span>
          </a>
        </div>
      </nav>
    </div>
  );
}