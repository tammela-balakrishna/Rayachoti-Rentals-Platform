import type { Metadata } from "next";
import "./globals.css";
import { PropertyDiscoveryProvider } from "@/components/PropertyDiscoveryProvider";
import { AuthProvider } from "@/components/AuthProvider";
import { AppChrome } from "@/components/auth/AppChrome";
import { LanguageProvider } from "@/components/LanguageProvider";

export const metadata: Metadata = {
  title: {
    default: "Rayachoti Rentals | Verified Homes & Shops — Bala Tech IT Solutions",
    template: "%s | Rayachoti Rentals",
  },
  description:
    "Find verified 1BHK, 2BHK, 3BHK houses, bachelor rooms, and commercial shops for rent in Rayachoti, Annamayya District, Andhra Pradesh.",
  keywords: [
    "house for rent in Rayachoti",
    "2BHK for rent in Rayachoti",
    "S.N. Colony Rayachoti rentals",
    "Masapeta house rent",
    "Bala Tech IT Solutions",
  ],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-canvas font-sans text-slate-900 antialiased selection:bg-brand-100 selection:text-brand-900">
        <AuthProvider>
        <LanguageProvider>
          <PropertyDiscoveryProvider><AppChrome>{children}</AppChrome></PropertyDiscoveryProvider>
        </LanguageProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
