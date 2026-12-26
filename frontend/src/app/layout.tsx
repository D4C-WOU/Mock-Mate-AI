import type { Metadata } from "next";
import { Providers } from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "MockMate AI",
  description: "Evidence-based technical interview preparation",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="bg-slate-950 text-slate-50 antialiased selection:bg-slate-700 selection:text-slate-100">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
