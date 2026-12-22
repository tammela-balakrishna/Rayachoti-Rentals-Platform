import { SITE_URL } from "@/lib/site";
import type { Metadata } from "next";
import "./globals.css";
import { PropertyDiscoveryProvider } from "@/components/PropertyDiscoveryProvider";
import { AuthProvider } from "@/components/AuthProvider";
import { AppChrome } from "@/components/auth/AppChrome";
import { LanguageProvider } from "@/components/LanguageProvider";
import { PwaInstallProvider } from "@/components/PwaInstall";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  openGraph:{siteName:"Rayachoti Rentals",type:"website",locale:"en_IN",title:"Rayachoti Rentals",description:"Discover rental homes and shops in Rayachoti."},
  twitter:{card:"summary",title:"Rayachoti Rentals"},
  appleWebApp:{capable:true,title:"Rayachoti Rentals"},
  icons:{icon:{url:"/icon.svg",type:"image/svg+xml"},apple:"/brand/pwa-192.png"},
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
          <PwaInstallProvider><PropertyDiscoveryProvider><AppChrome>{children}</AppChrome></PropertyDiscoveryProvider></PwaInstallProvider>
        </LanguageProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
