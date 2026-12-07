import type { Metadata } from "next";
import "./globals.css";

import { AuthProvider } from "@/components/auth/auth-provider";
import { Toaster } from "@/components/ui/toast";

export const metadata: Metadata = {
  title: "Electricity Demand Forecasting",
  description:
    "Hourly electricity demand forecasting powered by the IBM Granite " +
    "TinyTimeMixer model.",
};

// Pre-hydration script: resolve the theme and set the `.dark` class
// BEFORE React paints, so dark-mode pages do not flash in white first.
// The topbar's toggle persists the chosen value under this same key.
const THEME_INIT_SCRIPT = `
try {
  var t = localStorage.getItem('theme');
  var sys = window.matchMedia('(prefers-color-scheme: dark)').matches;
  if (t === 'dark' || (t !== 'light' && sys)) {
    document.documentElement.classList.add('dark');
  }
} catch (e) {}
`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-dvh antialiased">
        <AuthProvider>
          {children}
          <Toaster />
        </AuthProvider>
      </body>
    </html>
  );
}