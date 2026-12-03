import type { Metadata } from "next";
import Script from "next/script";
import "./globals.css";
import { RealtimeProvider } from "@/lib/realtime";
import { LanguageProvider } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "HRYAAR Digi-PoSH Board | Statutory Compliance System",
  description: "Next-generation statutory PoSH monitoring, assessment governance, and audit-ready reporting.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">
        <LanguageProvider>
          <RealtimeProvider>
            {children}
          </RealtimeProvider>
        </LanguageProvider>
        <Script
          src="https://accounts.google.com/gsi/client"
          strategy="afterInteractive"
        />
      </body>
    </html>
  );
}
