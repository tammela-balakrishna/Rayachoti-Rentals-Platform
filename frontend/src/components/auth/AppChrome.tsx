"use client";
import { usePathname } from "next/navigation";
import { useAppContext } from "@/components/LanguageProvider";
import { Header } from "@/components/Header";
import { FloatingRentalChat } from "@/components/FloatingRentalChat";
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
  "/account/security",
];
export function AppChrome({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const {user} = useAppContext();
  if (AUTH_ROUTES.includes(pathname))
    return <main id="main-content" className="min-h-screen bg-canvas">{children}</main>;
  const propertyPage=pathname.startsWith("/properties/");
  const dock=(!user||user.role==="tenant"||user.role==="landlord")&&!pathname.startsWith("/admin")&&!propertyPage;
  return (
    <div className={propertyPage?"rr-property-page":dock?"rr-has-dock":""}>
      <a href="#main-content" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[70] focus:rounded-lg focus:bg-white focus:p-3">Skip to content</a>
      <Header />
      <main id="main-content" className="mx-auto min-h-[80vh] max-w-7xl min-w-0 px-3 py-4 sm:px-6 lg:py-7">
        <LegalActions />
        {children}
      </main>
      <Footer />
      <FloatingRentalChat />
    </div>
  );
}
