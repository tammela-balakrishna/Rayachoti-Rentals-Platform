import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/components/AuthProvider";
import LegalActions from "@/components/LegalActions";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { LanguageProvider } from "@/components/LanguageProvider";

export const metadata: Metadata = {
  title: {
    default: "Rayachoti Rentals | Verified Homes & Shops — Bala Tech IT Solution",
    template: "%s | Rayachoti Rentals",
  },
  description:
    "Find verified 1BHK, 2BHK, 3BHK houses, bachelor rooms, and commercial shops for rent in Rayachoti, Annamayya District, Andhra Pradesh.",
  keywords: [
    "house for rent in Rayachoti",
    "2BHK for rent in Rayachoti",
    "S.N. Colony Rayachoti rentals",
    "Masapeta house rent",
    "Bala Tech IT Solution",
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
          <Header />
          <main className="mx-auto min-h-[80vh] max-w-7xl px-4 py-6 sm:px-6 lg:py-10">
            <LegalActions />
            {children}
          </main>
          <Footer />
        </LanguageProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
