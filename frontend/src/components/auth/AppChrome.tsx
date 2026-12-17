"use client";
import { usePathname } from "next/navigation";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import LegalActions from "@/components/LegalActions";
import type { ReactNode } from "react";
const AUTH_ROUTES = [
  "/login",
  "/signup",
  "/verify-email",
  "/forgot-password",
  "/reset-password",
  "/complete-profile",
  "/auth/callback",
  "/migrate-account",
  "/account/security",
];
export function AppChrome({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  if (AUTH_ROUTES.includes(pathname))
    return <main className="min-h-screen bg-canvas">{children}</main>;
  return (
    <>
      <Header />
      <main className="mx-auto min-h-[80vh] max-w-7xl px-4 py-6 sm:px-6 lg:py-10">
        <LegalActions />
        {children}
      </main>
      <Footer />
    </>
  );
}
